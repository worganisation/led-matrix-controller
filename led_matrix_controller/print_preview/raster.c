#include <math.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    float x, y, z;
} Point;

typedef struct {
    float cosine, sine, elevation_cosine, elevation_sine, scale, cx, cy, cz;
    float *depth;
    uint8_t *shade;
    int width, height;
} Camera;

/** Project a millimetre coordinate into screen pixels and camera depth. */
static Point project(const Camera *camera, Point point) {
    const float x = point.x - camera->cx;
    const float y = point.y - camera->cy;
    const float z = point.z - camera->cz;
    const float forward = camera->cosine * x + camera->sine * y;

    return (Point){
        camera->width * 0.5f + camera->scale * (-camera->sine * x + camera->cosine * y),
        camera->height * 0.5f + camera->scale * (forward * camera->elevation_sine - z * camera->elevation_cosine),
        forward * camera->elevation_cosine + z * camera->elevation_sine,
    };
}

/** Draw a clockwise triangle, keeping the nearest surface at each pixel. */
static void triangle(const Camera *camera, Point a, Point b, Point c, uint8_t shade) {
    const float bx = b.x - a.x, by = b.y - a.y;
    const float cx = c.x - a.x, cy = c.y - a.y;
    const float area = bx * cy - by * cx;
    if (area >= -1e-5f) {
        return;
    }

    const int left = (int)fmaxf(0, floorf(fminf(a.x, fminf(b.x, c.x))));
    const int right = (int)fminf(camera->width - 1, ceilf(fmaxf(a.x, fmaxf(b.x, c.x))));
    const int top = (int)fmaxf(0, floorf(fminf(a.y, fminf(b.y, c.y))));
    const int bottom = (int)fminf(camera->height - 1, ceilf(fmaxf(a.y, fmaxf(b.y, c.y))));

    for (int y = top; y <= bottom; ++y) {
        for (int x = left; x <= right; ++x) {
            const float px = x + 0.5f - a.x, py = y + 0.5f - a.y;
            const float u = (px * cy - py * cx) / area;
            const float v = (bx * py - by * px) / area;
            if (u < -1e-5f || v < -1e-5f || u + v > 1.00001f) {
                continue;
            }

            const int index = y * camera->width + x;
            const float depth = a.z + u * (b.z - a.z) + v * (c.z - a.z);
            if (depth > camera->depth[index]) {
                camera->depth[index] = depth;
                camera->shade[index] = shade;
            }
        }
    }
}

/** Shade an extrusion face with ambient light and a camera-relative key light. */
static uint8_t lighting(const Camera *camera, Point normal) {
    const float right = -camera->sine * normal.x + camera->cosine * normal.y;
    const float forward = camera->cosine * normal.x + camera->sine * normal.y;
    const float up = camera->elevation_cosine * normal.z - camera->elevation_sine * forward;
    const float toward_viewer = camera->elevation_sine * normal.z + camera->elevation_cosine * forward;
    const float light = fmaxf(0, 0.72f * up - 0.36f * right + 0.59f * toward_viewer);

    return (uint8_t)(91 + 99 * light + 50 * fmaxf(0, toward_viewer));
}

/** Draw extrusion segments with start XYZ, end XYZ, width and layer height. */
void render(const float *roads, size_t count, const float *center, float angle,
            float elevation, float scale, int width, int height, float *depth,
            uint8_t *shade) {
    const Camera camera = {
        cosf(angle), sinf(angle), cosf(elevation), sinf(elevation), scale,
        center[0], center[1], center[2], depth, shade, width, height,
    };
    const unsigned int faces[6][4] = {
        {0, 1, 2, 3}, {7, 6, 5, 4}, {0, 4, 5, 1},
        {2, 6, 7, 3}, {3, 7, 4, 0}, {1, 5, 6, 2},
    };

    for (size_t i = 0; i < count; ++i, roads += 8) {
        const float dx = roads[3] - roads[0], dy = roads[4] - roads[1];
        const float length = sqrtf(dx * dx + dy * dy);
        if (length < 0.001f) {
            continue;
        }

        const float along_x = dx / length, along_y = dy / length;
        const float half_width = roads[6] * 0.5f;
        const float side_x = -along_y * half_width, side_y = along_x * half_width;
        const float overlap_x = roads[6] * 0.18f * along_x;
        const float overlap_y = roads[6] * 0.18f * along_y;
        const float ax = roads[0] - overlap_x, ay = roads[1] - overlap_y;
        const float bx = roads[3] + overlap_x, by = roads[4] + overlap_y;
        const float az = roads[2], bz = roads[5], thickness = roads[7] + 0.015f;
        const Point corners[8] = {
            {ax + side_x, ay + side_y, az}, {ax - side_x, ay - side_y, az},
            {bx - side_x, by - side_y, bz}, {bx + side_x, by + side_y, bz},
            {ax + side_x, ay + side_y, az - thickness}, {ax - side_x, ay - side_y, az - thickness},
            {bx - side_x, by - side_y, bz - thickness}, {bx + side_x, by + side_y, bz - thickness},
        };
        const Point normals[6] = {
            {0, 0, 1}, {0, 0, -1}, {-along_x, -along_y, 0},
            {along_x, along_y, 0}, {-along_y, along_x, 0}, {along_y, -along_x, 0},
        };

        Point projected[8];
        for (unsigned int j = 0; j < 8; ++j) {
            projected[j] = project(&camera, corners[j]);
        }

        for (unsigned int face = 0; face < 6; ++face) {
            const unsigned int *indices = faces[face];
            const uint8_t value = lighting(&camera, normals[face]);
            const Point a = projected[indices[0]], b = projected[indices[1]];
            const Point c = projected[indices[2]], d = projected[indices[3]];
            triangle(&camera, a, b, c, value);
            triangle(&camera, a, c, d, value);
        }
    }
}
