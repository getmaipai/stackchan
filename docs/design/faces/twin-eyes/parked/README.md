# Parked: tall-eyes silhouettes, glow, pale cyan, squash

Status: parked (2026-11-26). Not in `firmware/patches/ORDER`, not built into any image. The default face is the original Big eyes (patch SF254); the tall eyes (SF249 to SF252) stay selectable and unchanged.

What is here:

- `SF255-tall-eyes-silhouettes.patch.txt`: the patch (on top of SF254), with its intent in the header.
- `twineyes_core_test.parked.c`: the C test for the parked core (the current test plus the silhouette, glow, color and squash checks); it passes against the parked header.
- `sil-after.png`, `options2.png`: renders of 16 states and of the face color, glow and night options at 320 by 240, from the virtual unit renderer.
- `kit_real.parked.cc`: the renderer command that takes the two new options.

Why parked: the owner asked for two round balls (the original Big eyes) as the default, and the fidelity work now makes the Board's looks with sprites. Pick this up only if the tall eyes are wanted again; measure the draw tasks (largest free internal block) first.
