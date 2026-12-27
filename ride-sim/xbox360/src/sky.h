// Clock, weather, sun, sky, the light that reaches the ground and the camera's exposure.
#pragma once
#include "world.h"
enum { WEATHERS = 7 }; extern const char *const WEATHER_NAME[WEATHERS];
typedef struct {
	float hour, cloud, rain, fog, wind, wet, pud, night, phase, flash; int kind; float left; bool changing; int speed;      // the state; speed: 0 stopped, 1 three minutes an hour, 2 one minute, 3 real time
	v3 sun, light, light_rgb, moon;      // true sun, where light comes from, its strength
	v3 fog_far, fog_sun; float fog_k; float sh[3][4]; float env_k, expo; v3 sky_mean;
	float strike;      // metres to a lightning that has just struck, or 0
} sky_state;
extern sky_state sky;
void sky_open(void); void sky_jump(int kind); void sky_kind(int kind); void sky_now(void);      // sky_now: work everything out at once
void sky_tick(float dt, bool run, v3 eye); void sky_draw(const view *v); v3 sun_vector(float hour);
