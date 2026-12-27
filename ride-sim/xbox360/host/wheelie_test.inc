	printf("wheelies\n");
	for (int k = 0; k < 3; k++) for (int q = 0; q < 4; q++) {
		static const float GAS[] = { .25f, .6f, 1, 1 }, SPD[] = { 12, 20, 25, 8 }; ride r = mk(k, q == 3 ? 4 : 0, flat); RUNUP(r, SPD[q] / 3.6f);
		float up = 0, mx = 0, mn = 9, v0 = r.v, best = 0; for (int i = 0; i < 960; i++) { controls c = inp(GAS[q], 0, 0, 0); c.wheelie = 1; if (i > 600) c.steer = .4f; ride_tick(&r, DT, &c); float n = ride_nose(&r); if (r.wh_t > 0 && !up) up = i * DT; mx = maxf(mx, n); if (i > 240) mn = minf(mn, n); best = maxf(best, r.wh_t); if (getenv("TRACE") && atoi(getenv("TRACE")) == k * 10 + q && i % 12 == 0) printf("   t %.2f n %.1f om %.2f v %.1f pull %.0f nf %.0f nr %.0f aim %.1f\n", i * DT, n / DEG, r.om, r.v * 3.6f, r.fdrive, r.nf, r.nr, r.wh_aim / DEG); }
		float v1 = r.v, hit = 0; for (int i = 0; i < 240; i++) { T(r, inp(.3f, 0, 0, 0)); hit = maxf(hit, r.hit); }
		ok(best > 5 && !r.crash && r.wh_t == 0, "%s gas %.0f%% on %s: up after %.2f s, highest %.0f deg, held above %.0f deg for %.1f s, balance %.0f deg, %.0f -> %.0f km/h, comes down with knock %.2f", SPEC[k].id, GAS[q] * 100, SURFACE_NAME[surf], up, mx / DEG, mn / DEG, best, r.balance / DEG, v0 * 3.6f, v1 * 3.6f, hit);
	}
	for (int k = 0; k < 3; k++) {      // without help too much gas goes over backwards, and the rear brake saves it
		ride r = mk(k, 0, flat); RUNUP(r, 5); r.assist = false; int n = 0; while (!r.crash && n++ < 1200) { controls c = inp(1, 0, 0, 0); c.wheelie = 1; c.shift = 1; ride_tick(&r, DT, &c); } printf("  alone, full gas: %s after %.1f s, highest nose %.0f deg\n", r.crash ? r.why : "stays up", n * DT, ride_nose(&r) / DEG);
		r = mk(k, 0, flat); RUNUP(r, 5); r.assist = false; n = 0; while (ride_nose(&r) < r.balance - .12f && n++ < 900) { controls c = inp(1, 0, 0, 0); c.wheelie = 1; c.shift = 1; ride_tick(&r, DT, &c); } bool past = ride_nose(&r) > r.balance - .12f; for (int i = 0; i < 240; i++) T(r, inp(0, 0, 0, 1)); ok(!past || (!r.crash && ride_nose(&r) < .1f), "%s the rear brake brings the front down (%s)", SPEC[k].id, past ? "was past balance" : "never got there");
		r = mk(k, 0, flat); RUNUP(r, 5); float mx = 0; for (int i = 0; i < 1200; i++) { controls c = inp(1, 0, 0, 0); c.shift = 1; ride_tick(&r, DT, &c); mx = maxf(mx, ride_nose(&r)); } ok(!r.crash, "%s with help, leaning back at full gas stays in control, highest %.0f deg", SPEC[k].id, mx / DEG);
	}
