"""Cycles selection for the isolated background process. Never save preferences."""

BACKENDS = ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI")
CHOICES = ("AUTO", "CPU", *BACKENDS)


def select_device(context, requested="AUTO"):
    """Prefer an available GPU family. Ignore stale devices from other drivers."""
    cycles = context.scene.cycles
    cycles.device = "CPU"
    if requested == "CPU":
        return "CPU"
    try:
        prefs = context.preferences.addons["cycles"].preferences
        supported = {item[0] for item in prefs.get_device_types(context)}
    except Exception as exc:
        if requested != "AUTO":
            raise RuntimeError(f"Cannot query Cycles for {requested}") from exc
        print(f"Cycles discovery failed, using CPU: {exc}")
        return "CPU"

    for backend in BACKENDS if requested == "AUTO" else (requested,):
        if backend not in supported:
            continue
        try:
            # Query only this backend. A compiled backend can have no active GPU.
            devices = prefs.get_devices_for_type(backend)
            if not any(d.type == backend for d in devices):
                continue
            prefs.compute_device_type = backend
            for device in devices:
                device.use = device.type == backend
            cycles.device = "GPU"
            return backend
        except Exception as exc:
            print(f"Cycles {backend} unavailable: {exc}")
    if requested != "AUTO":
        raise RuntimeError(f"No usable Cycles {requested} device. Try --device auto or cpu.")
    return "CPU"


def render_still(render, scene, report):
    """On a recoverable GPU error, retry this view once and stay on CPU."""
    def draw():
        if "FINISHED" not in render(write_still=True):
            raise RuntimeError("Cycles cancelled the render")

    try:
        draw()
    except RuntimeError as exc:
        if report["requested_device"] != "AUTO" or report["render_device"] == "CPU":
            raise
        report["fallback_from"] = report["render_device"]
        print(f"Cycles {report['fallback_from']} failed, retrying on CPU: {exc}", flush=True)
        scene.cycles.device = "CPU"
        report["render_device"] = "CPU"
        draw()
