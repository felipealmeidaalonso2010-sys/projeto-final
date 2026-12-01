-- ROTA LOCAL - esquema MySQL 8+
-- Em hospedagens como Aiven, crie/seleciona o banco pelo painel e ajuste o USE abaixo.
-- Exemplo para MySQL local:
-- CREATE DATABASE rota_local CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE rota_local;

CREATE TABLE IF NOT EXISTS usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    senha_hash VARCHAR(255) NOT NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS categorias (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(80) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS pontos_turisticos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(160) NOT NULL,
    descricao TEXT NOT NULL,
    uf CHAR(2) NOT NULL,
    cidade VARCHAR(120) NOT NULL,
    endereco VARCHAR(255) NULL,
    latitude DOUBLE NOT NULL,
    longitude DOUBLE NOT NULL,
    imagem_url VARCHAR(700) NULL,
    usuario_id INT NOT NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_pontos_usuario FOREIGN KEY (usuario_id)
        REFERENCES usuarios(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_pontos_uf (uf),
    INDEX idx_pontos_cidade (cidade),
    INDEX idx_pontos_criado_em (criado_em)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS avaliacoes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    ponto_id INT NOT NULL,
    usuario_id INT NOT NULL,
    estrelas TINYINT NOT NULL,
    comentario TEXT NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_avaliacoes_ponto FOREIGN KEY (ponto_id)
        REFERENCES pontos_turisticos(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_avaliacoes_usuario FOREIGN KEY (usuario_id)
        REFERENCES usuarios(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT uq_avaliacao_usuario_ponto UNIQUE (usuario_id, ponto_id),
    CONSTRAINT chk_avaliacao_estrelas CHECK (estrelas BETWEEN 1 AND 5),
    INDEX idx_avaliacoes_ponto (ponto_id),
    INDEX idx_avaliacoes_usuario (usuario_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS ponto_categoria (
    ponto_id INT NOT NULL,
    categoria_id INT NOT NULL,
    PRIMARY KEY (ponto_id, categoria_id),
    CONSTRAINT fk_pc_ponto FOREIGN KEY (ponto_id)
        REFERENCES pontos_turisticos(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_pc_categoria FOREIGN KEY (categoria_id)
        REFERENCES categorias(id) ON UPDATE CASCADE ON DELETE CASCADE,
    INDEX idx_pc_categoria (categoria_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Categorias iniciais (pode executar novamente sem duplicar).
INSERT IGNORE INTO categorias (nome) VALUES
    ('Natureza'),
    ('História'),
    ('Cultura'),
    ('Lazer'),
    ('Gastronomia'),
    ('Arquitetura'),
    ('Religião');