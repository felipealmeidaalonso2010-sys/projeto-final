import mimetypes
import os
import uuid
from pathlib import Path

import boto3
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from models import Category, Review, TouristPoint, User, db

api = Blueprint("api", __name__)
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


def get_current_user():
    identity = get_jwt_identity()
    try:
        return db.session.get(User, int(identity))
    except (TypeError, ValueError):
        return None


def point_payload(point: TouristPoint, average: float = 0, review_count: int = 0) -> dict:
    return {
        "id": point.id,
        "name": point.name,
        "description": point.description,
        "uf": point.uf,
        "city": point.city,
        "address": point.address,
        "latitude": point.latitude,
        "longitude": point.longitude,
        "image_url": point.image_url,
        "created_by": point.creator.name if point.creator else None,
        "categories": [{"id": category.id, "name": category.name} for category in point.categories],
        "average_rating": round(float(average or 0), 2),
        "review_count": int(review_count or 0),
        "created_at": point.created_at.isoformat() if point.created_at else None,
    }


@api.post("/auth/register")
def register():
    """Create a user account.
    ---
    tags:
      - Autenticação
    consumes:
      - application/json
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [name, email, password]
          properties:
            name: {type: string, example: "Ana Silva"}
            email: {type: string, example: "ana@email.com"}
            password: {type: string, example: "senha-forte-123"}
    responses:
      201:
        description: Conta criada
      400:
        description: Dados inválidos ou e-mail já utilizado
    """
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not name or len(name) > 120:
        return jsonify({"error": "Informe um nome válido (até 120 caracteres)."}), 400
    if not email or "@" not in email or len(email) > 255:
        return jsonify({"error": "Informe um e-mail válido."}), 400
    if len(password) < 8:
        return jsonify({"error": "A senha precisa ter pelo menos 8 caracteres."}), 400

    user = User(name=name, email=email, password_hash=generate_password_hash(password))
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Este e-mail já está cadastrado."}), 409

    token = create_access_token(identity=str(user.id))
    return jsonify({"message": "Conta criada com sucesso.", "access_token": token, "user": {"id": user.id, "name": user.name, "email": user.email}}), 201


@api.post("/auth/login")
def login():
    """Authenticate and return a JWT access token.
    ---
    tags:
      - Autenticação
    consumes:
      - application/json
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [email, password]
          properties:
            email: {type: string, example: "ana@email.com"}
            password: {type: string, example: "senha-forte-123"}
    responses:
      200:
        description: Login efetuado
      401:
        description: Credenciais inválidas
    """
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "E-mail ou senha incorretos."}), 401

    token = create_access_token(identity=str(user.id))
    return jsonify({"access_token": token, "user": {"id": user.id, "name": user.name, "email": user.email}})


@api.get("/auth/me")
@jwt_required()
def me():
    """Return the authenticated user.
    ---
    tags:
      - Autenticação
    security:
      - Bearer: []
    responses:
      200:
        description: Dados do usuário
      401:
        description: Token ausente ou inválido
    """
    user = get_current_user()
    if not user:
        return jsonify({"error": "Usuário não encontrado."}), 404
    return jsonify({"user": {"id": user.id, "name": user.name, "email": user.email}})


@api.get("/categories")
def list_categories():
    """List the available tourist categories.
    ---
    tags:
      - Categorias
    responses:
      200:
        description: Lista de categorias
    """
    categories = Category.query.order_by(Category.name.asc()).all()
    return jsonify([{"id": category.id, "name": category.name} for category in categories])


@api.get("/points")
def list_points():
    """List points and their average review score.
    ---
    tags:
      - Pontos turísticos
    parameters:
      - in: query
        name: uf
        type: string
      - in: query
        name: city
        type: string
      - in: query
        name: q
        type: string
        description: Search in point name and description
      - in: query
        name: category_id
        type: integer
      - in: query
        name: limit
        type: integer
        default: 100
    responses:
      200:
        description: Pontos encontrados
    """
    stats = db.session.query(
        Review.point_id.label("point_id"),
        func.avg(Review.stars).label("average"),
        func.count(Review.id).label("total"),
    ).group_by(Review.point_id).subquery()

    query = db.session.query(TouristPoint, stats.c.average, stats.c.total).outerjoin(
        stats, stats.c.point_id == TouristPoint.id
    ).options(selectinload(TouristPoint.categories))

    uf = request.args.get("uf", "").strip().upper()
    city = request.args.get("city", "").strip()
    search = request.args.get("q", "").strip()
    category_id = request.args.get("category_id", type=int)
    limit = min(max(request.args.get("limit", 100, type=int) or 100, 1), 200)

    if uf:
        query = query.filter(TouristPoint.uf == uf)
    if city:
        query = query.filter(TouristPoint.city == city)
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(TouristPoint.name.ilike(pattern), TouristPoint.description.ilike(pattern)))
    if category_id:
        query = query.join(TouristPoint.categories).filter(Category.id == category_id)

    rows = query.order_by(TouristPoint.created_at.desc()).limit(limit).all()
    return jsonify([point_payload(point, average, total) for point, average, total in rows])


@api.post("/points")
@jwt_required()
def create_point():
    """Create a tourist point. Requires a JWT token.
    ---
    tags:
      - Pontos turísticos
    security:
      - Bearer: []
    consumes:
      - application/json
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [name, description, uf, city, latitude, longitude, category_ids]
          properties:
            name: {type: string}
            description: {type: string}
            uf: {type: string, example: "SP"}
            city: {type: string, example: "Bauru"}
            address: {type: string}
            latitude: {type: number, example: -22.3145}
            longitude: {type: number, example: -49.0587}
            image_url: {type: string}
            category_ids: {type: array, items: {type: integer}}
    responses:
      201:
        description: Ponto criado
      400:
        description: Dados inválidos
      401:
        description: Token ausente ou inválido
    """
    user = get_current_user()
    if not user:
        return jsonify({"error": "Usuário não encontrado."}), 404

    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    description = str(data.get("description", "")).strip()
    uf = str(data.get("uf", "")).strip().upper()
    city = str(data.get("city", "")).strip()
    address = str(data.get("address", "")).strip() or None

    try:
        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))
        category_ids = list({int(value) for value in data.get("category_ids", [])})
    except (TypeError, ValueError):
        return jsonify({"error": "Latitude, longitude e categorias precisam ser válidas."}), 400

    if not name or len(name) > 160 or not description or not uf or len(uf) != 2 or not city:
        return jsonify({"error": "Preencha nome, descrição, UF e cidade corretamente."}), 400
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return jsonify({"error": "Coordenadas fora do intervalo permitido."}), 400
    if not category_ids:
        return jsonify({"error": "Selecione pelo menos uma categoria."}), 400

    categories = Category.query.filter(Category.id.in_(category_ids)).all()
    if len(categories) != len(category_ids):
        return jsonify({"error": "Uma ou mais categorias não existem."}), 400

    point = TouristPoint(
        name=name,
        description=description,
        uf=uf,
        city=city,
        address=address,
        latitude=latitude,
        longitude=longitude,
        image_url=str(data.get("image_url", "")).strip() or None,
        user_id=user.id,
        categories=categories,
    )
    db.session.add(point)
    db.session.commit()
    return jsonify({"message": "Ponto turístico cadastrado.", "point": point_payload(point)}), 201


@api.get("/points/<int:point_id>")
def get_point(point_id: int):
    """Get a tourist point by ID.
    ---
    tags:
      - Pontos turísticos
    parameters:
      - in: path
        name: point_id
        required: true
        type: integer
    responses:
      200:
        description: Detalhes do ponto
      404:
        description: Ponto não encontrado
    """
    stats = db.session.query(func.avg(Review.stars), func.count(Review.id)).filter(Review.point_id == point_id).first()
    point = TouristPoint.query.options(selectinload(TouristPoint.categories)).filter_by(id=point_id).first_or_404()
    return jsonify(point_payload(point, stats[0], stats[1]))


@api.get("/points/<int:point_id>/reviews")
def list_reviews(point_id: int):
    """List reviews for a point.
    ---
    tags:
      - Avaliações
    parameters:
      - in: path
        name: point_id
        required: true
        type: integer
    responses:
      200:
        description: Avaliações
    """
    if not db.session.get(TouristPoint, point_id):
        return jsonify({"error": "Ponto turístico não encontrado."}), 404
    reviews = Review.query.filter_by(point_id=point_id).order_by(Review.created_at.desc()).all()
    return jsonify([{
        "id": review.id,
        "stars": review.stars,
        "comment": review.comment,
        "user_name": review.user.name if review.user else "Usuário",
        "created_at": review.created_at.isoformat(),
    } for review in reviews])


@api.post("/points/<int:point_id>/reviews")
@jwt_required()
def create_review(point_id: int):
    """Create one review per user for a point.
    ---
    tags:
      - Avaliações
    security:
      - Bearer: []
    consumes:
      - application/json
    parameters:
      - in: path
        name: point_id
        required: true
        type: integer
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [stars]
          properties:
            stars: {type: integer, minimum: 1, maximum: 5}
            comment: {type: string}
    responses:
      201:
        description: Avaliação criada
      400:
        description: Nota inválida
      409:
        description: Usuário já avaliou este ponto
    """
    user = get_current_user()
    point = db.session.get(TouristPoint, point_id)
    if not point:
        return jsonify({"error": "Ponto turístico não encontrado."}), 404
    data = request.get_json(silent=True) or {}
    try:
        stars = int(data.get("stars"))
    except (TypeError, ValueError):
        return jsonify({"error": "A nota deve ser um número de 1 a 5."}), 400
    if stars < 1 or stars > 5:
        return jsonify({"error": "A nota deve ser de 1 a 5 estrelas."}), 400
    comment = str(data.get("comment", "")).strip() or None
    if comment and len(comment) > 1500:
        return jsonify({"error": "O comentário deve ter até 1500 caracteres."}), 400

    review = Review(point_id=point.id, user_id=user.id, stars=stars, comment=comment)
    db.session.add(review)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Você já avaliou este ponto turístico."}), 409
    return jsonify({"message": "Avaliação registrada.", "review_id": review.id}), 201


@api.post("/uploads")
@jwt_required()
def upload_image():
    """Upload a point image to Backblaze B2 or local storage.
    ---
    tags:
      - Imagens
    security:
      - Bearer: []
    consumes:
      - multipart/form-data
    parameters:
      - in: formData
        name: image
        type: file
        required: true
    responses:
      201:
        description: Imagem enviada
      400:
        description: Arquivo inválido
    """
    image = request.files.get("image")
    if not image or not image.filename:
        return jsonify({"error": "Selecione uma imagem."}), 400

    original_name = secure_filename(image.filename)
    extension = Path(original_name).suffix.lower().lstrip(".")
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        return jsonify({"error": "Formato inválido. Use JPG, PNG ou WEBP."}), 400

    key = f"uploads/{uuid.uuid4().hex}.{extension}"
    content_type = image.mimetype or mimetypes.guess_type(original_name)[0] or "application/octet-stream"
    b2_values = [
        current_app.config.get("B2_ENDPOINT_URL"),
        current_app.config.get("B2_BUCKET"),
        current_app.config.get("B2_KEY_ID"),
        current_app.config.get("B2_APP_KEY"),
    ]

    if all(b2_values):
        client = boto3.client(
            "s3",
            endpoint_url=current_app.config["B2_ENDPOINT_URL"],
            aws_access_key_id=current_app.config["B2_KEY_ID"],
            aws_secret_access_key=current_app.config["B2_APP_KEY"],
            region_name=current_app.config.get("B2_REGION") or None,
        )
        client.put_object(
            Bucket=current_app.config["B2_BUCKET"],
            Key=key,
            Body=image.stream,
            ContentType=content_type,
        )
        public_base = current_app.config.get("B2_PUBLIC_BASE_URL")
        if public_base:
            image_url = f"{public_base}/{key}"
        else:
            image_url = client.generate_presigned_url(
                "get_object",
                Params={"Bucket": current_app.config["B2_BUCKET"], "Key": key},
                ExpiresIn=604800,
            )
        return jsonify({"image_url": image_url, "storage": "backblaze-b2"}), 201

    # Local fallback is useful during development; Render's local disk is ephemeral.
    upload_dir = Path(current_app.root_path) / "static" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    local_name = f"{uuid.uuid4().hex}.{extension}"
    image.save(upload_dir / local_name)
    return jsonify({"image_url": f"/static/uploads/{local_name}", "storage": "local"}), 201