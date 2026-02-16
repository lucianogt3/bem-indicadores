import os
from datetime import datetime, date
from functools import wraps
import logging
from logging.handlers import RotatingFileHandler

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from sqlalchemy import func, select

from config import Config
from models import db, User, Sector, Indicator, Entry, EntryValue


def create_app():
    # =========================
    # APP + INSTANCE NO PROJETO
    # =========================
    base_dir = os.path.abspath(os.path.dirname(__file__))
    instance_dir = os.path.join(base_dir, "instance")
    os.makedirs(instance_dir, exist_ok=True)

    app = Flask(__name__, instance_path=instance_dir, instance_relative_config=True)
    app.config.from_object(Config)

    # garante DB no instance/app.db
    db_path = os.path.join(instance_dir, "app.db")
    db_path_uri = db_path.replace("\\", "/")
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path_uri}"

    app.config.setdefault("SQLALCHEMY_TRACK_MODIFICATIONS", False)

    # =========================
    # LOGGING (arquivo)
    # =========================
    log_file = os.path.join(instance_dir, "errors.log")
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=2_000_000,
        backupCount=3,
        encoding="utf-8"
    )
    file_handler.setLevel(logging.ERROR)
    file_handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))

    # evita duplicar handler em reload do debug
    if not any(isinstance(h, RotatingFileHandler) for h in app.logger.handlers):
        app.logger.addHandler(file_handler)

    # =========================
    # INIT EXTENSIONS
    # =========================
    db.init_app(app)

    # ============= LOGIN =============
    login_manager = LoginManager()
    login_manager.login_view = "login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    def admin_required(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("login"))
            if current_user.role != "admin":
                flash("Acesso restrito ao administrador.", "error")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapper

    # =========================
    # ERROR HANDLERS (sem esconder debug)
    # =========================
    @app.errorhandler(500)
    def internal_error(e):
        # loga stacktrace no arquivo
        app.logger.exception("500 Internal Server Error: %s", e)
        # se você quiser template:
        # return render_template("500.html"), 500
        return "Erro interno (veja instance/errors.log)", 500

    @app.errorhandler(404)
    def not_found(e):
        return "Página não encontrada (404).", 404

    # ============= SEED =============
    def seed_if_empty():
        db.create_all()

        if not User.query.first():
            admin = User(username="admin", full_name="Administrador", role="admin", is_active=True)
            admin.set_password("admin123")
            db.session.add(admin)

            db.session.add_all([
                Sector(name="Posto 1", sort_order=1, is_active=True),
                Sector(name="Posto 2", sort_order=2, is_active=True),
            ])

            seeds = [
                ("Nº de pacientes com LPP na admissão", "lpp_admissao", "pacientes", 10),
                ("Nº de pacientes", "total_pacientes", "pacientes", 1),
                ("Nº de pacientes com SVD", "svd", "pacientes", 20),
                ("Nº de pacientes sem identificação", "sem_identificacao", "pacientes", 30),
                ("Nº de pacientes com sinais de infecção", "sinais_infeccao", "pacientes", 40),
                ("Nº de pacientes com sonda nasoenteral", "sne", "pacientes", 50),
                ("Nº de perda acidental de PICC", "perda_picc", "eventos", 60),
                ("Nº de pacientes com AVP", "avp", "pacientes", 70),
                ("Nº de flebites", "flebites", "eventos", 80),
                ("Nº de quedas", "quedas", "eventos", 90),
                ("Erro na administração de medicamentos", "erro_medicacao", "eventos", 100),
                ("Nº de pacientes que faltaram medicação do horário", "faltou_medicacao_horario", "pacientes", 110),
                ("Nº de pacientes com identificação", "com_identificacao", "pacientes", 120),
                ("Nº de pacientes com pulseira", "com_pulseira", "pacientes", 130),
            ]
            for name, code, unit, order in seeds:
                db.session.add(Indicator(name=name, code=code, unit=unit, sort_order=order, is_active=True))

            db.session.commit()

    @app.before_request
    def _ensure_seeded():
        if not getattr(app, "_seeded", False):
            seed_if_empty()
            app._seeded = True

    # ============= HELPERS =============
    def to_int(v):
        if v is None:
            return 0
        s = str(v).strip()
        if s == "":
            return 0
        try:
            n = int(s)
            return n if n >= 0 else 0
        except Exception:
            return 0

    def parse_date(s):
        try:
            return datetime.strptime(s, "%Y-%m-%d").date()
        except Exception:
            return None

    def can_edit_or_delete(entry: Entry) -> bool:
        return (entry.user_id == current_user.id) or (current_user.role == "admin")

    # ============= AUTH =============
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = (request.form.get("username") or "").strip()
            password = request.form.get("password") or ""

            user = User.query.filter_by(username=username).first()
            if not user or not user.is_active or not user.check_password(password):
                flash("Usuário ou senha inválidos.", "error")
                return render_template("login.html")

            login_user(user)
            return redirect(url_for("dashboard"))

        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("login"))

    @app.route("/")
    @login_required
    def home():
        return redirect(url_for("register"))

    # ============= CRIAR REGISTRO =============
    @app.route("/registro", methods=["GET", "POST"])
    @login_required
    def register():
        sectors = Sector.query.filter_by(is_active=True).order_by(Sector.sort_order.asc(), Sector.name.asc()).all()
        indicators = Indicator.query.filter_by(is_active=True).order_by(Indicator.sort_order.asc(), Indicator.name.asc()).all()

        if request.method == "POST":
            date_ref_str = (request.form.get("date_ref") or "").strip()
            sector_id = (request.form.get("sector_id") or "").strip()
            shift = (request.form.get("shift") or "").strip()
            notes = (request.form.get("notes") or "").strip()

            if not date_ref_str or not sector_id or not shift:
                flash("Preencha: Data, Setor e Turno.", "error")
                return render_template("register.html", sectors=sectors, indicators=indicators, today=date.today().isoformat())

            date_ref = parse_date(date_ref_str)
            if not date_ref:
                flash("Data inválida.", "error")
                return render_template("register.html", sectors=sectors, indicators=indicators, today=date.today().isoformat())

            sector = db.session.get(Sector, int(sector_id)) if sector_id.isdigit() else None
            if not sector or not sector.is_active:
                flash("Setor inválido.", "error")
                return render_template("register.html", sectors=sectors, indicators=indicators, today=date.today().isoformat())

            entry = Entry(
                date_ref=date_ref,
                shift=shift,
                sector_id=sector.id,
                user_id=current_user.id,
                notes=notes,
                is_active=True,
                updated_at=datetime.utcnow(),
            )
            db.session.add(entry)
            db.session.flush()

            for ind in indicators:
                key = f"ind_{ind.id}"
                val = to_int(request.form.get(key))
                db.session.add(EntryValue(entry_id=entry.id, indicator_id=ind.id, value_int=val))

            db.session.commit()
            flash("Registro salvo com sucesso!", "ok")
            return redirect(url_for("records"))

        return render_template("register.html", sectors=sectors, indicators=indicators, today=date.today().isoformat())

    # ============= LISTAR REGISTROS =============
    @app.route("/registros")
    @login_required
    def records():
        q_sector = (request.args.get("sector_id") or "").strip()
        q_shift = (request.args.get("shift") or "").strip()
        q_start = (request.args.get("start") or "").strip()
        q_end = (request.args.get("end") or "").strip()
        show_inactive = (request.args.get("show_inactive") or "").strip()  # "1" para mostrar

        query = Entry.query

        if show_inactive != "1":
            query = query.filter(Entry.is_active.is_(True))

        if q_sector and q_sector.isdigit():
            query = query.filter(Entry.sector_id == int(q_sector))

        if q_shift:
            query = query.filter(Entry.shift == q_shift)

        if q_start:
            d = parse_date(q_start)
            if d:
                query = query.filter(Entry.date_ref >= d)

        if q_end:
            d = parse_date(q_end)
            if d:
                query = query.filter(Entry.date_ref <= d)

        entries = query.order_by(Entry.date_ref.desc(), Entry.created_at.desc()).limit(200).all()
        sectors = Sector.query.order_by(Sector.sort_order.asc(), Sector.name.asc()).all()

        return render_template(
            "records.html",
            entries=entries,
            sectors=sectors,
            q_sector=q_sector,
            q_shift=q_shift,
            q_start=q_start,
            q_end=q_end,
            show_inactive=show_inactive
        )

    # ============= TELA CONFIRMA EXCLUSÃO (GET) =============
    @app.route("/registros/<int:entry_id>/excluir", methods=["GET"])
    @login_required
    def delete_record(entry_id):
        entry = db.session.get(Entry, entry_id)
        if not entry:
            flash("Registro não encontrado.", "error")
            return redirect(url_for("records"))

        if not can_edit_or_delete(entry):
            flash("Você não tem permissão para excluir este registro.", "error")
            return redirect(url_for("records"))

        return render_template("excluir.html", entry=entry)

    # ============= EXCLUSÃO LÓGICA (POST) =============
    @app.route("/registros/<int:entry_id>/inativar", methods=["POST"])
    @login_required
    def inactivate_record(entry_id):
        entry = db.session.get(Entry, entry_id)
        if not entry:
            flash("Registro não encontrado.", "error")
            return redirect(url_for("records"))

        if not can_edit_or_delete(entry):
            flash("Você não tem permissão para inativar este registro.", "error")
            return redirect(url_for("records"))

        if not entry.is_active:
            flash("Este registro já está inativo.", "error")
            return redirect(url_for("records"))

        entry.is_active = False
        entry.inactive_at = datetime.utcnow()
        entry.inactive_by_user_id = current_user.id
        entry.updated_at = datetime.utcnow()

        db.session.commit()
        flash("Registro inativado (exclusão lógica).", "ok")
        return redirect(url_for("records"))

    # ============= REATIVAR (POST) =============
    @app.route("/registros/<int:entry_id>/reativar", methods=["POST"])
    @login_required
    def reactivate_record(entry_id):
        entry = db.session.get(Entry, entry_id)
        if not entry:
            flash("Registro não encontrado.", "error")
            return redirect(url_for("records"))

        if current_user.role != "admin":
            flash("Apenas administrador pode reativar.", "error")
            return redirect(url_for("records"))

        entry.is_active = True
        entry.inactive_at = None
        entry.inactive_by_user_id = None
        entry.updated_at = datetime.utcnow()

        db.session.commit()
        flash("Registro reativado.", "ok")
        return redirect(url_for("records"))

    # ============= DASHBOARD (SÓ ATIVOS) =============
    @app.route("/dashboard")
    @login_required
    def dashboard():
        sectors = Sector.query.filter_by(is_active=True).order_by(Sector.sort_order.asc(), Sector.name.asc()).all()
        indicators = Indicator.query.filter_by(is_active=True).order_by(Indicator.sort_order.asc(), Indicator.name.asc()).all()

        q_sector = (request.args.get("sector_id") or "").strip()
        q_shift = (request.args.get("shift") or "").strip()
        q_start = (request.args.get("start") or "").strip()
        q_end = (request.args.get("end") or "").strip()

        start_d = parse_date(q_start) or date.today().replace(day=1)
        end_d = parse_date(q_end) or date.today()

        entries_q = Entry.query.filter(
            Entry.is_active.is_(True),
            Entry.date_ref.between(start_d, end_d)
        )

        if q_sector and q_sector.isdigit():
            entries_q = entries_q.filter(Entry.sector_id == int(q_sector))
        if q_shift:
            entries_q = entries_q.filter(Entry.shift == q_shift)

        entry_ids_subq = entries_q.with_entities(Entry.id).subquery()
        entry_ids_select = select(entry_ids_subq.c.id)

        totals = (
            db.session.query(
                Indicator.id,
                Indicator.name,
                Indicator.unit,
                func.coalesce(func.sum(EntryValue.value_int), 0)
            )
            .join(EntryValue, EntryValue.indicator_id == Indicator.id)
            .filter(EntryValue.entry_id.in_(entry_ids_select))
            .group_by(Indicator.id)
            .order_by(Indicator.sort_order.asc(), Indicator.name.asc())
            .all()
        )
        totals_map = [{"id": t[0], "name": t[1], "unit": t[2] or "", "total": int(t[3])} for t in totals]

        series_rows = (
            db.session.query(
                Entry.date_ref,
                EntryValue.indicator_id,
                func.coalesce(func.sum(EntryValue.value_int), 0)
            )
            .join(EntryValue, EntryValue.entry_id == Entry.id)
            .filter(Entry.id.in_(entry_ids_select))
            .group_by(Entry.date_ref, EntryValue.indicator_id)
            .order_by(Entry.date_ref.asc())
            .all()
        )

        series = {}
        dates_json = sorted({r[0].isoformat() for r in series_rows})
        for d, ind_id, v in series_rows:
            ds = d.isoformat()
            series.setdefault(str(ind_id), {})[ds] = int(v)

        total_records = entries_q.count()
        days_diff = (end_d - start_d).days + 1
        avg_per_day = round(total_records / days_diff, 1) if days_diff > 0 and total_records > 0 else 0
        active_indicators_count = Indicator.query.filter_by(is_active=True).count()

        shift_counts = (
            db.session.query(Entry.shift, func.count(Entry.id))
            .filter(Entry.id.in_(entry_ids_select))
            .group_by(Entry.shift)
            .all()
        )
        shift_data = {shift: count for shift, count in shift_counts}

        return render_template(
            "dashboard.html",
            sectors=sectors,
            indicators=indicators,
            totals=totals_map,
            series_json=series,
            dates_json=dates_json,
            q_sector=q_sector,
            q_shift=q_shift,
            q_start=start_d.isoformat(),
            q_end=end_d.isoformat(),
            is_admin=(current_user.role == "admin"),
            total_records=total_records,
            avg_per_day=avg_per_day,
            active_indicators_count=active_indicators_count,
            shift_data=shift_data,
        )

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5015, debug=True)
