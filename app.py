"""Modal app: the calculator web page, plus a weekly price check."""
import modal

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("fastapi[standard]")
    .add_local_dir("web", "/root/web")
    .add_local_python_source("gpucost")
    .add_local_file("gpucost/prices.json", "/root/gpucost/prices.json")
)
app = modal.App("gpu-cost-calculator", image=image)


@app.function(max_containers=3)
@modal.concurrent(max_inputs=20)
@modal.asgi_app()
def calculator():
    from gpucost.api import web

    return web


@app.function(schedule=modal.Cron("0 16 * * 1"))  # Mondays, 16:00 UTC
def weekly_price_check():
    from gpucost.price_check import main

    problems = main()
    if problems:  # fail the run so it stands out in the dashboard
        raise RuntimeError("Prices need a review:\n" + "\n".join(problems))
