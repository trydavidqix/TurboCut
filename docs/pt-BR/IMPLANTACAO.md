# Implantação do TurboCut

> Os arquivos de Docker, Nginx e Traefik citados neste guia são do projeto original e ainda não estão neste repositório. O TurboCut roda sem eles, como na [instalação](../../README.pt-BR.md#instalação).

[English](../DEPLOY.md) · [Início](../../README.pt-BR.md)

## Servidor com Docker

1. Prepare um servidor Linux, Docker e um domínio apontado para ele. Para várias pessoas, a configuração de referência é de pelo menos 8 núcleos, 16 GB de RAM e 200 GB de disco.
2. Copie `.env.example` para `.env`. Preencha `TURBOCUT_DOMAIN` e `POSTGRES_PASSWORD`. Se o servidor for dedicado ao TurboCut, use `COMPOSE_PROFILES=own-https` para subir o Caddy junto com o aplicativo e o PostgreSQL.
3. Execute `docker compose up -d --build`. O primeiro início cria as tabelas e prepara o modelo padrão de inglês. Para baixar o modelo de português, execute `docker compose exec app python -m studio.fetch_model pt`.
4. Abra o endereço HTTPS, cadastre sua conta e conceda a administração com `docker compose exec app python -m studio.admin grant admin@example.com`. O painel administrativo fica em `/admin`.
5. Se deseja usar um provedor de IA, configure-o no painel **IA** ou por variáveis de ambiente.

Para usar o servidor web existente, omita o perfil `own-https` e configure o encaminhamento para o TurboCut em `127.0.0.1:8765`. Há exemplos para Nginx e Traefik em deploy.

## Conexão com as redes sociais

Em **Configurações → Aplicativos conectados**, um administrador cadastra o identificador e segredo do aplicativo que controla. Use o endereço de retorno que aparece no painel. Cada usuário então escolhe **Conectar** e dá permissão na página da rede.

| Rede | Configuração do aplicativo |
|---|---|
| YouTube | Cliente OAuth do tipo Web application no Google Cloud com a YouTube Data API v3. Para login Google e publicação do YouTube, use respectivamente os retornos `/auth/google/callback` e `/oauth/youtube/callback`. |
| Instagram | Aplicativo Business na Meta com Instagram API e login do Instagram. A conta deve ser profissional. O Instagram precisa alcançar a URL HTTPS assinada do vídeo. |
| TikTok | Login Kit e Content Posting API (Direct Post) com os escopos `user.info.basic` e `video.publish`. |

As permissões aplicáveis à publicação dependem da revisão do aplicativo por cada plataforma.

## E-mail, armazenamento e operação

- Configure `TURBOCUT_SMTP_*` e `TURBOCUT_MAIL_FROM` para o envio de confirmações e instruções de recuperação de senha. Use `TURBOCUT_VERIFY_EMAIL=1` para exigir confirmação.
- Faça backup dos volumes `data` e `pgdata`. Para exportar o banco, use `docker compose exec db pg_dump -U turbocut turbocut > backup.sql`.
- `TURBOCUT_JOB_WORKERS` e `TURBOCUT_MAX_LIVE` controlam a quantidade de tarefas simultâneas. Use um processo de aplicativo por diretório de dados.
- Com Cloudflare em modo proxy, use `TURBOCUT_CLIENT_IP_HEADER=CF-Connecting-IP` e SSL/TLS Full (strict). O TurboCut aceita o cabeçalho de conexões que vêm da Cloudflare. A opção `TURBOCUT_UPLOAD_PART_MB` controla o tamanho de cada parte de um upload.
- Para transcrever em outro servidor, use a configuração em deploy/gpu e defina `TURBOCUT_ASR_URL`, `TURBOCUT_ASR_TOKEN` e os idiomas no serviço remoto. Mantenha essa porta em uma rede privada. O motor local transcreve na própria máquina.
- Antes de atualizar, siga o caminho usado pela sua instalação e mantenha cópias de `.env`, `storage.json` e dos dados. Com Docker, a atualização usual é `git pull` seguido de `docker compose up -d --build`.
