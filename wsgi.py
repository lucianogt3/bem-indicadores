import app as app_module

application = getattr(app_module, "app", None) or getattr(app_module, "application", None)

if application is None and hasattr(app_module, "create_app"):
    application = app_module.create_app()

if application is None:
    raise RuntimeError("Não achei o objeto Flask. Esperado: app, application ou create_app() no app.py")
