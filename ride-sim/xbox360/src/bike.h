// The machine under the rider and the rider: moving parts, hands on the grips, arms and legs.
#pragma once
#include "world.h"
typedef struct { xf rig; float steer, tf, tr, spin_f, spin_r, thr, bf, br, lean, crouch; v3 sway; bool rider, inside; v3 paint; float lamp, brake, ground; } bike_look;      // inside: the camera is on the rider, so head and chest only throw shadows
typedef struct { v3 hip, chest, eye; bool seated; xf steer; v3 head_l, tail, grip_l0, grip_r0; } bike_info;      // in the machine's own space
extern bike_info bike; extern xf bike_rig;
void bikes_open(void (*tick)(float)); void bike_use(int kind); void bike_pose(const bike_look *l, float dt); void bike_draw(const view *v); void bike_shadow(void);
