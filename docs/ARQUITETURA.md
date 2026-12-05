# Arquitetura do notIFica

Visão geral da arquitetura do backend, gerada a partir do código em `app/`.

## 1. Arquitetura geral

```mermaid
flowchart LR
    subgraph CLIENTES["Clientes"]
        FE["Frontend (Vite/React)"]
        TV["TV institucional"]
    end

    subgraph DEPLOY["Deploy"]
        CRON["Vercel Cron<br/>0 12 * * *"]
        GUN["Gunicorn<br/>app:app"]
    end

    subgraph FLASK["Aplicação Flask (app/)"]
        PROXY["ProxyFix + CORS"]
        API["flask-smorest<br/>OpenAPI /docs"]
        JWTM["flask-jwt-extended<br/>access 5min / refresh 7d"]

        AUTH["auth<br/>/auth/*"]
        POST["postagens<br/>/postagens/*"]
        NEWS["noticias<br/>/noticias/*"]
        CAR["carrossel<br/>/carrossel"]
    end

    subgraph DADOS["Persistência"]
        DB[("PostgreSQL / Supabase")]
        MIG["Alembic / Flask-Migrate"]
    end

    subgraph EXT["Serviços externos"]
        SUAP["SUAP<br/>OAuth + API RH"]
        DS["DeepSeek API"]
        CLD["Cloudinary"]
        RSS["Feeds RSS<br/>UOL, G1, CNN, Metrópoles"]
    end

    FE --> PROXY
    TV --> CAR
    CRON --> NEWS

    PROXY --> API
    API --> AUTH
    API --> POST
    API --> NEWS
    API --> CAR

    AUTH -->|login/callback| SUAP
    AUTH -->|emite JWT| JWTM
    POST --> JWTM
    NEWS --> JWTM

    POST -->|moderação de texto| DS
    POST -->|upload de imagem| CLD
    NEWS -->|upload de imagem| CLD
    NEWS -->|coleta periódica| RSS

    AUTH --> DB
    POST --> DB
    NEWS --> DB
    CAR -->|agrega notícias e postagens| DB
    MIG --> DB
```

## 2. Ciclo de vida da postagem (moderação por IA)

```mermaid
flowchart TD
    A["Aluno envia postagem<br/>POST /postagens"] --> B["moderar_postagem()<br/>DeepSeek"]
    B -->|"aprovada"| C["Estado.APROVADA"]
    B -->|"revisao"| D["Estado.REVISAO"]
    B -->|"negada"| E["Estado.NEGADA"]

    C --> F{"Visibilidade informada?"}
    F -->|sim| G["PUBLICADA / RASCUNHO"]
    F -->|não| H["PUBLICADA (default)"]

    D --> I["Admin:<br/>POST /postagens/revisar"]
    I -->|"aprovada"| C
    I -->|"negada"| E

    C --> J["Entra no /carrossel se<br/>PUBLICADA e criada há menos de 24h"]

    UPDATE["Aluno edita título/corpo<br/>PUT /postagens/id"] -->|texto mudou| B
    UPDATE -->|estado != APROVADA| K["Força RASCUNHO"]
```

## 3. Login via SUAP

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant API as Flask /auth
    participant SUAP as SUAP
    participant DB as PostgreSQL

    FE->>API: GET /auth/suap/login
    API->>SUAP: authorize_redirect
    SUAP-->>FE: tela de login
    SUAP->>API: GET /auth/suap/callback?code
    API->>SUAP: authorize_access_token
    API->>SUAP: GET /api/rh/eu
    SUAP-->>API: dados do usuário
    alt servidor
        API->>SUAP: GET /api/rh/servidor-resumido
        SUAP-->>API: setor
    end
    API->>DB: upsert Usuario (por matrícula)
    API-->>FE: redirect + cookies access/refresh
```

## Resumo

- **Monólito Flask** dividido em 4 blueprints registrados no mesmo `Api` (`auth`, `postagens`, `noticias`, `carrossel`), com OpenAPI em `/docs`.
- **Dois perfis de conteúdo**: postagens de alunos (passam por moderação DeepSeek) e notícias (criadas por admin/servidor ou coletadas de RSS).
- **Carrossel** é um agregador de leitura: junta notícias de servidores (com vencimento ou <24h), notícias de portal e postagens aprovadas/publicadas, embaralha e devolve para a TV.
- **Autenticação** híbrida: JWT em header/cookie, access curto + refresh, usuário carregado por `user_lookup_loader`.
- **Integrações externas**: SUAP (OAuth/RH), DeepSeek (moderação), Cloudinary (imagens) e feeds RSS (cron do Vercel).
