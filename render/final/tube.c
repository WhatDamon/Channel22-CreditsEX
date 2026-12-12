#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#define W 1280
#define H 720
static int map[H][W], light[H][W];
#ifdef _WIN32
__declspec(dllexport)
#endif
void tube(unsigned char *src, unsigned char *dst, unsigned seed, int damage,
          int fade, int matte, int weather) {
  if (!light[360][640])
    for (int y = 0; y < H; y++)
      for (int x = 0; x < W; x++) {
        float u = (x - 640) / 640.f, v = (y - 360) / 360.f, r = u * u + v * v;
        int i = roundf(640 + u * (628 + 9 * r)),
            j = roundf(360 + v * (353 + 5 * r));
        map[y][x] = (i < 0 || i >= W || j < 0 || j >= H) ? -1 : j * W + i;
        light[y][x] = (y % 3 == 0 ? 227 : 277) * (1 - .114 * r);
      }
  const float close = matte / 1024.f;
  const float edge = 160*close;
  const float feather = 1+36*close*(1-close);
  int off = 0, span = 0;
  for (int y = 0; y < H; y++) {
    seed = 1664525 * seed + 1013904223;
    if (span-- <= 0) {
      off = 0;
      if ((seed >> 24) < damage) {
        span = 1 + (seed % 19);
        off = ((int)(seed >> 16) % 111 - 55) * damage / 14;
      }
    }
    int base = 1 + damage / 6 + abs(off) / 11;
    for (int x = 0; x < W; x++) {
      int i = map[y][x];
      unsigned char *out = dst + 3 * (W * y + x);
      if (i < 0) {
        out[0] = out[1] = out[2] = 0;
        continue;
      }
      // The aperture stays stable even when the picture loses horizontal sync.
      int col=i%W;
      float exposure=1.f;
      if (matte) {
        float distance=(col < 640 ? col : 1279-col)-edge;
        if(distance < -feather){out[0]=out[1]=out[2]=0;continue;}
        if(distance < feather){float f=.5f+.5f*distance/feather; exposure=f*f*(3-2*f);}
      }
      i = (i / W) * W + (i % W + off + W) % W;
      int d = base;
      int a = i % W;
      if (a < d + 5 || a >= W - d - 5)
        d = 0;
      seed = 1664525 * seed + 1013904223;
      int noise = (int)(seed >> 29) - 3;
      int g = light[y][x] * fade >> 8;
      if (weather) {
        float u=(x-640)/480.f, v=(y-360)/360.f;
        int beam[3]={138,296,274};
        int crt=beam[y%3]*(1-.123f*(u*u+v*v));
        g+=(crt-g)*weather/1024;
      }
      g=(int)(g*exposure);
      for (int c = 0; c < 3; c++) {
        int k = 3 * (i + (c - 1) * d) + c;
        int l = a > 4 && a < W - 5 && d == 0 ? 3 : 0;
        if (d)
          l = 3;
        int v = (((src[k] * 12 + src[k - l] + 2 * src[k + l] + src[k + 4 * l]) *
                  g) >>
                 12) +
                noise;
        out[c] = v < 0 ? 0 : v > 255 ? 255 : v;
      }
    }
  }
}
