# Rota Local 🧭

Aplicação web para descobrir, cadastrar e avaliar pontos turísticos. O projeto reúne frontend, API REST, banco de dados MySQL, mapa Leaflet/OpenStreetMap, consulta de estados e municípios pela API do IBGE, documentação Swagger e opção de guardar imagens no Backblaze B2.

## O que já está implementado

- **Banco MySQL:** cinco tabelas (`usuarios`, `categorias`, `pontos_turisticos`, `avaliacoes` e `ponto_categoria`), com chaves primárias, estrangeiras, índices e restrições.
- **Autenticação:** cadastro e login com hash de senha usando `generate_password_hash` e verificação por `check_password_hash`. A API entrega um token JWT para rotas protegidas.
- **Pontos turísticos:** criar, listar e consultar detalhes; filtrar por UF, cidade e texto; associar um ponto a várias categorias.
- **Avaliações:** nota de 1 a 5 e comentário. Cada usuário pode avaliar cada ponto uma vez.
- **Média de estrelas:** a listagem usa `AVG`, `COUNT` e agrupamento por ponto; existe também uma consulta SQL isolada em `sql/queries.sql`.
- **Documentação:** Swagger/Flasgger em `/apidocs`.
- **Frontend:** layout responsivo, mapa Leaflet com tiles do OpenStreetMap, marcadores, cadastro e detalhes dos pontos.
- **IBGE:** os selects de UF e município são carregados dinamicamente no navegador.
- **Imagens:** upload no Backblaze B2 por API S3 compatível; sem as credenciais, o sistema usa `static/uploads` como alternativa local para desenvolvimento.
- **Deploy:** `render.yaml` e `Procfile` já incluídos.

## Estrutura de pastas

```text
rota_local/
├── app.py                  # Inicialização do Flask e configuração do Swagger
├── models.py               # Modelos SQLAlchemy e relacionamentos
├── routes.py               # Endpoints REST
├── requirements.txt        # Dependências Python
├── .env.example            # Modelo das variáveis de ambiente
├── .gitignore              # Ignora segredos, ambientes virtuais e arquivos locais
├── Procfile                # Comando de inicialização do servidor
├── render.yaml             # Blueprint de deploy no Render
├── README.md
├── sql/
│   ├── schema.sql          # Criação das cinco tabelas e categorias iniciais
│   └── queries.sql         # Consulta da média de estrelas (AVG/GROUP BY)
├── templates/index.html    # Interface
├── static/
│   ├── css/styles.css
│   └── js/app.js
└── tests/                  # Testes automatizados da API
```

## 1. Requisitos

- Python 3.11 ou 3.12.
- MySQL 8.0.16 ou superior (local, Aiven ou outro serviço MySQL compatível).
- Navegador atualizado e conexão com a internet para carregar os tiles do mapa, a API do IBGE e as bibliotecas CDN.

## 2. Criar o banco de dados

### MySQL local

1. Abra o MySQL Workbench ou o terminal do MySQL.
2. Crie o banco:

```sql
CREATE DATABASE rota_local
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

3. Selecione o banco (`USE rota_local;`) e execute todo o arquivo `sql/schema.sql`.
4. Confira se as cinco tabelas apareceram: `usuarios`, `categorias`, `pontos_turisticos`, `avaliacoes` e `ponto_categoria`.

> O `schema.sql` já tem `USE rota_local;`. Se o banco criado no painel tiver outro nome (por exemplo, no Aiven), altere essa linha para o nome correto antes de executar. O usuário do banco precisa ter permissão para criar tabelas e constraints.

### Aiven ou outro MySQL hospedado

1. Crie uma instância MySQL e um banco no painel do provedor.
2. Copie o host, a porta, o nome do banco, o usuário e a senha.
3. Baixe o certificado CA do provedor quando a conexão exigir TLS.
4. Execute `sql/schema.sql` no banco hospedado, selecionando o nome do banco correto no `USE`.

As chaves estrangeiras deste projeto são:

- `pontos_turisticos.usuario_id` → `usuarios.id`;
- `avaliacoes.ponto_id` → `pontos_turisticos.id`;
- `avaliacoes.usuario_id` → `usuarios.id`;
- `ponto_categoria.ponto_id` → `pontos_turisticos.id`;
- `ponto_categoria.categoria_id` → `categorias.id`.

## 3. Preparar e executar o Flask localmente

Na pasta do projeto, crie e ative um ambiente virtual.

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

**macOS/Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Abra `.env` e ajuste pelo menos `SECRET_KEY`, `JWT_SECRET_KEY` e `DATABASE_URL`.

Exemplo para MySQL local:

```dotenv
DATABASE_URL=mysql+pymysql://root:SUA_SENHA@localhost:3306/rota_local?charset=utf8mb4
```

Exemplo de formato para banco hospedado:

```dotenv
DATABASE_URL=mysql+pymysql://USUARIO:SENHA@HOST:PORTA/NOME_DO_BANCO?charset=utf8mb4
MYSQL_SSL_CA=/caminho/para/ca.pem
```

**Atenção:** se a senha tiver caracteres especiais, como `@`, `#`, `/` ou `:`, eles precisam ser codificados para URL antes de montar a `DATABASE_URL`. Nunca coloque senhas reais no GitHub. O arquivo `.env` já está listado no `.gitignore`.

Execute a aplicação:

```bash
python app.py
```

Acesse:

- Aplicação: `http://127.0.0.1:5000`
- Swagger: `http://127.0.0.1:5000/apidocs`
- Verificação da aplicação: `http://127.0.0.1:5000/api/health`
- Verificação do banco: `http://127.0.0.1:5000/api/db-check`

### Alternativa: criar as tabelas pelos modelos

Para um teste rápido, sem importar `schema.sql`, o Flask oferece:

```bash
flask --app app init-db
flask --app app seed-categories
```

O comando `init-db` cria as tabelas mapeadas pelos modelos. Em um projeto que vai usar o script SQL como entrega principal, prefira executar `sql/schema.sql`; não é necessário executar os dois métodos. As categorias iniciais já são inseridas pelo `schema.sql`.

## 4. Testar a média das avaliações

Execute `sql/queries.sql` no MySQL. A primeira consulta mostra todos os pontos, mesmo os que ainda não receberam avaliação; para esses, a média aparece como `0`.

O núcleo da consulta é:

```sql
SELECT ponto_id, AVG(estrelas) AS media_estrelas, COUNT(*) AS total_avaliacoes
FROM avaliacoes
GROUP BY ponto_id;
```

A API também executa esse agrupamento ao montar `GET /api/points`, então a média exibida nos cartões é calculada a partir das avaliações gravadas no banco, e não de um valor fixo.

## 5. Rotas da API

Todas as respostas são JSON. Rotas marcadas como protegidas precisam do cabeçalho `Authorization: Bearer SEU_TOKEN`.

| Método | Rota | Acesso | Função |
|---|---|---|---|
| `GET` | `/api/health` | Público | Verifica se a aplicação está disponível |
| `GET` | `/api/db-check` | Público | Testa a conexão com o banco |
| `POST` | `/api/auth/register` | Público | Cria usuário e retorna token |
| `POST` | `/api/auth/login` | Público | Confere e-mail/senha e retorna token |
| `GET` | `/api/auth/me` | Protegido | Retorna o usuário autenticado |
| `GET` | `/api/categories` | Público | Lista categorias |
| `GET` | `/api/points` | Público | Lista pontos; aceita `uf`, `city`, `q` e `category_id` |
| `POST` | `/api/points` | Protegido | Cadastra um ponto turístico |
| `GET` | `/api/points/{id}` | Público | Consulta detalhes e média do ponto |
| `GET` | `/api/points/{id}/reviews` | Público | Lista avaliações |
| `POST` | `/api/points/{id}/reviews` | Protegido | Registra uma avaliação |
| `POST` | `/api/uploads` | Protegido | Envia imagem para B2 ou armazenamento local |

### Exemplo de cadastro e login

```http
POST /api/auth/register
Content-Type: application/json

{
  "name": "Ana Silva",
  "email": "ana@email.com",
  "password": "senha-forte-123"
}
```

Resposta de sucesso contém `access_token`. Use esse valor nas rotas protegidas.

### Exemplo de cadastro de ponto

```http
POST /api/points
Authorization: Bearer SEU_TOKEN
Content-Type: application/json

{
  "name": "Parque Exemplo",
  "description": "Área verde para passeio e lazer.",
  "uf": "SP",
  "city": "Bauru",
  "address": "Centro",
  "latitude": -22.3145,
  "longitude": -49.0587,
  "category_ids": [1]
}
```

### Exemplo de avaliação

```http
POST /api/points/1/reviews
Authorization: Bearer SEU_TOKEN
Content-Type: application/json

{
  "stars": 5,
  "comment": "Lugar muito agradável."
}
```

## 6. Upload de imagens

### Desenvolvimento local (plano B)

Sem as quatro variáveis obrigatórias do B2, os arquivos são gravados em `static/uploads/`. Essa pasta está no `.gitignore` para evitar enviar fotos de usuários ao repositório.

### Backblaze B2 (recomendado para produção)

1. Crie um bucket no Backblaze B2.
2. Crie uma Application Key com acesso ao bucket escolhido e permissão de leitura/escrita dos arquivos necessários.
3. Copie o endpoint S3, o nome do bucket, o Key ID, o Application Key e a região.
4. Preencha no `.env` (local) ou nas Environment Variables do Render:

```dotenv
B2_ENDPOINT_URL=https://s3.REGIAO.backblazeb2.com
B2_BUCKET=nome-do-bucket
B2_KEY_ID=seu-key-id
B2_APP_KEY=sua-application-key
B2_REGION=REGIAO
B2_PUBLIC_BASE_URL=https://fXXX.backblazeb2.com/file/nome-do-bucket
```

O `B2_PUBLIC_BASE_URL` é opcional. Configure-o com o endereço público real do seu bucket para que as URLs gravadas no banco não expirem. Sem ele, o código gera uma URL pré-assinada com validade de sete dias, adequada para teste e buckets privados, mas não ideal como URL permanente de imagem.

**Importante:** o armazenamento local é apenas um plano B de desenvolvimento. O disco local de um serviço web do Render pode ser efêmero; para manter as imagens depois de reinicializações e deploys, configure o B2 ou outro armazenamento persistente.

## 7. Subir o projeto no GitHub

Na pasta raiz:

```bash
git init
git add .
git commit -m "feat: cria projeto inicial Rota Local"
git branch -M main
git remote add origin https://github.com/felipealmeidaalonso2010-sys/projeto-final.git
git push -u origin main
```

Antes do primeiro `git add`, confirme que `.env` não está sendo versionado:

```bash
git status --short
```

O repositório do projeto está em `felipealmeidaalonso2010-sys/projeto-final`. Cada integrante pode clonar o repositório, criar uma branch, fazer commits e abrir Pull Requests.

Exemplo para outro integrante:

```bash
git clone https://github.com/felipealmeidaalonso2010-sys/projeto-final.git
cd rota-local
git checkout -b feat/minha-tarefa
```

Não compartilhem o `.env` pelo GitHub ou em commits. Cada integrante configura seu próprio `.env` local.

## 8. Deploy no Render

O `render.yaml` já contém o serviço web, o comando de instalação, o comando Gunicorn e o endpoint de health check.

1. Envie o repositório ao GitHub.
2. No Render, escolha **New → Blueprint** e conecte o repositório. Como alternativa, crie um **Web Service** com Runtime `Python`.
3. Use:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app`
   - Health Check Path: `/api/health`
4. Preencha as variáveis `DATABASE_URL` e `MYSQL_SSL_CA` (quando o provedor exigir TLS), além das variáveis do Backblaze B2.
5. Faça o deploy e confira `/api/health`, `/api/db-check` e `/apidocs` no domínio gerado.

As chaves `SECRET_KEY` e `JWT_SECRET_KEY` são geradas pelo Blueprint. Não coloque credenciais diretamente no `render.yaml`; ele deixa os valores sensíveis como variáveis a preencher no painel.

O banco MySQL precisa estar acessível pela internet a partir do Render. Se o provedor limitar IPs de origem, ajuste a allowlist conforme a documentação do provedor. O banco não é criado pelo Render Blueprint: crie-o no MySQL/Aiven e execute `schema.sql` uma vez.

## 9. Executar os testes

Com o ambiente virtual ativado:

```bash
pytest -q
```

Os testes cobrem health check, cadastro/login, criação de ponto, criação de avaliação, média calculada e bloqueio de avaliação duplicada.

## 10. Observações importantes

- A aplicação está preparada para receber a conexão com o **banco do Lucas**, mas não contém usuário, senha, host ou certificado desse banco. É necessário inserir os dados reais em `DATABASE_URL` e, se necessário, `MYSQL_SSL_CA`.
- A API do IBGE e os tiles do OpenStreetMap são carregados pelo navegador; portanto, precisam de conexão com a internet.
- O projeto é uma base funcional para desenvolvimento acadêmico. Antes de uso público, configure origens CORS específicas, política de privacidade, moderação de conteúdo, limites de requisição e backups do banco.
- O token de acesso expira em duas horas. O frontend guarda o token em `sessionStorage`, que é limpo ao fechar a sessão do navegador.

## Referências técnicas

- [Documentação de localidades do IBGE](https://servicodados.ibge.gov.br/api/docs/localidades)
- [Leaflet](https://leafletjs.com/reference.html)
- [OpenStreetMap - política de uso dos tiles](https://operations.osmfoundation.org/policies/tiles/)
- [Flask no Render](https://render.com/docs/deploy-flask)
- [Variáveis de ambiente no Render](https://render.com/docs/configure-environment-variables)
- [API S3 compatível do Backblaze B2](https://www.backblaze.com/docs/cloud-storage-s3-compatible-api)