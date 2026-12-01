from datetime import datetime

from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()

ponto_categoria = db.Table(
    "ponto_categoria",
    db.Column("ponto_id", db.Integer, db.ForeignKey("pontos_turisticos.id", ondelete="CASCADE"), primary_key=True),
    db.Column("categoria_id", db.Integer, db.ForeignKey("categorias.id", ondelete="CASCADE"), primary_key=True),
)


class User(db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column("nome", db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column("senha_hash", db.String(255), nullable=False)
    created_at = db.Column("criado_em", db.DateTime, nullable=False, default=datetime.utcnow)


class Category(db.Model):
    __tablename__ = "categorias"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column("nome", db.String(80), nullable=False, unique=True)
    points = db.relationship("TouristPoint", secondary=ponto_categoria, back_populates="categories")


class TouristPoint(db.Model):
    __tablename__ = "pontos_turisticos"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column("nome", db.String(160), nullable=False)
    description = db.Column("descricao", db.Text, nullable=False)
    uf = db.Column(db.String(2), nullable=False, index=True)
    city = db.Column("cidade", db.String(120), nullable=False, index=True)
    address = db.Column("endereco", db.String(255), nullable=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    image_url = db.Column("imagem_url", db.String(700), nullable=True)
    user_id = db.Column("usuario_id", db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False)
    created_at = db.Column("criado_em", db.DateTime, nullable=False, default=datetime.utcnow)

    creator = db.relationship("User", backref=db.backref("tourist_points", lazy=True))
    categories = db.relationship("Category", secondary=ponto_categoria, back_populates="points", lazy="selectin")
    reviews = db.relationship("Review", back_populates="point", cascade="all, delete-orphan", lazy=True)


class Review(db.Model):
    __tablename__ = "avaliacoes"
    __table_args__ = (db.UniqueConstraint("usuario_id", "ponto_id", name="uq_avaliacao_usuario_ponto"),)

    id = db.Column(db.Integer, primary_key=True)
    point_id = db.Column("ponto_id", db.Integer, db.ForeignKey("pontos_turisticos.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column("usuario_id", db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True)
    stars = db.Column("estrelas", db.Integer, nullable=False)
    comment = db.Column("comentario", db.Text, nullable=True)
    created_at = db.Column("criado_em", db.DateTime, nullable=False, default=datetime.utcnow)

    point = db.relationship("TouristPoint", back_populates="reviews")
    user = db.relationship("User", backref=db.backref("reviews", lazy=True))
