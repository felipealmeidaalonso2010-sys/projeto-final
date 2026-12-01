import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flasgger import Swagger
from sqlalchemy import text

from models import db

load_dotenv()

SWAGGER_TEMPLATE = {
    "swagger": "2.0",
    "info": {
        "title": "Rota Local API",
        "description": "API para cadastro e avaliação de pontos turísticos.",
        "version": "1.0.0",
    },
    "securityDefinitions": {
        "Bearer": {
            "type": "apiKey",
            "name": "Authorization",
            "in": "header",
            "description": "Informe: Bearer <seu_token>",
        }
    },
}


def normalize_database_url(url: str | None) -> str:
    """Normalize provider URLs and offer SQLite for a quick local first run."""
    if not url:
        instance_dir = Path(__file__).resolve().parent / "instance"
        instance_dir.mkdir(exist_ok=True)
        return f"sqlite:///{instance_dir / 'rota_local.db'}"
    if url.startswith("mysql://"):
        return url.replace("mysql://", "mysql+pymysql://", 1)
    return url


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-only-change-this-secret"),
        JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY", "dev-only-change-this-jwt-secret"),
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(hours=2),
        SQLALCHEMY_DATABASE_URI=normalize_database_url(os.getenv("DATABASE_URL")),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "pool_recycle": 280},
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        B2_ENDPOINT_URL=os.getenv("B2_ENDPOINT_URL"),
        B2_BUCKET=os.getenv("B2_BUCKET"),
        B2_KEY_ID=os.getenv("B2_KEY_ID"),
        B2_APP_KEY=os.getenv("B2_APP_KEY"),
        B2_REGION=os.getenv("B2_REGION"),
        B2_PUBLIC_BASE_URL=os.getenv("B2_PUBLIC_BASE_URL", "").rstrip("/"),
    )

    ssl_ca = os.getenv("MYSQL_SSL_CA")
    if ssl_ca:
        app.config["SQLALCHEMY_ENGINE_OPTIONS"]["connect_args"] = {"ssl": {"ca": ssl_ca}}

    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    JWTManager(app)

    origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip()]
    CORS(app, resources={r"/api/*": {"origins": origins or "*"}})
    Swagger(app, template=SWAGGER_TEMPLATE)

    from routes import api
    app.register_blueprint(api, url_prefix="/api")

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/api/health")
    def health():
        """Basic process health check.
        ---
        tags:
          - Sistema
        responses:
          200:
            description: Aplicação disponível
        """
        return jsonify({"status": "ok", "project": "Rota Local"})

    @app.get("/api/db-check")
    def db_check():
        """Check database connectivity.
        ---
        tags:
          - Sistema
        responses:
          200:
            description: Banco conectado
          503:
            description: Falha de conexão com o banco
        """
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify({"status": "ok", "database": "connected"})
        except Exception:
            db.session.rollback()
            app.logger.exception("Falha ao testar conexão com o banco")
            return jsonify({"status": "error", "database": "unavailable"}), 503

    @app.cli.command("init-db")
    def init_db_command():
        """Create tables from the SQLAlchemy models (convenient for development)."""
        with app.app_context():
            db.create_all()
        print("Tabelas criadas.")

    @app.cli.command("seed-categories")
    def seed_categories_command():
        """Insert the starter tourist categories."""
        from models import Category
        defaults = ["Natureza", "História", "Cultura", "Lazer", "Gastronomia", "Arquitetura", "Religião"]
        with app.app_context():
            for name in defaults:
                if not Category.query.filter_by(name=name).first():
                    db.session.add(Category(name=name))
            db.session.commit()
        print("Categorias iniciais cadastradas.")

    @app.errorhandler(404)
    def not_found(_error):
        if os.getenv("FLASK_ENV") == "development":
            return jsonify({"error": "Rota não encontrada"}), 404
        return jsonify({"error": "Recurso não encontrado"}), 404

    @app.errorhandler(413)
    def file_too_large(_error):
        return jsonify({"error": "Arquivo muito grande. O limite é 5 MB."}), 413

    @app.errorhandler(500)
    def internal_error(_error):
        db.session.rollback()
        app.logger.exception("Erro interno não tratado")
        return jsonify({"error": "Erro interno do servidor"}), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG", "true").lower() == "true")