-- Média de estrelas de cada ponto turístico, inclusive pontos sem avaliação.
-- A subconsulta calcula AVG e COUNT agrupando pelo ponto_id.
SELECT
    p.id,
    p.nome,
    p.cidade,
    p.uf,
    ROUND(COALESCE(av.media_estrelas, 0), 2) AS media_estrelas,
    COALESCE(av.total_avaliacoes, 0) AS total_avaliacoes
FROM pontos_turisticos AS p
LEFT JOIN (
    SELECT
        ponto_id,
        AVG(estrelas) AS media_estrelas,
        COUNT(*) AS total_avaliacoes
    FROM avaliacoes
    GROUP BY ponto_id
) AS av ON av.ponto_id = p.id
ORDER BY media_estrelas DESC, total_avaliacoes DESC, p.nome ASC;

-- Alternativa direta para conferir somente pontos que já receberam avaliações.
SELECT
    p.id,
    p.nome,
    ROUND(AVG(a.estrelas), 2) AS media_estrelas,
    COUNT(a.id) AS total_avaliacoes
FROM pontos_turisticos AS p
INNER JOIN avaliacoes AS a ON a.ponto_id = p.id
GROUP BY p.id, p.nome
ORDER BY media_estrelas DESC;