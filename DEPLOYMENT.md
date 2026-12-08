# Déploiement — Social Media Research Agent

## 1. Local (développement)

```bash
cd social-media-research-agent
uv venv --python 3.11
uv pip install -r requirements.txt
cp .env.example .env            # RESEARCH_PROVIDER=mock par défaut
PYTHONPATH=. .venv/Scripts/python -m pytest -q
```

Lancer les portails :

```bash
OPERATOR_KEYS="un-secret-de-16-caracteres-min" PYTHONPATH=. \
  .venv/Scripts/python -m smra.cli ui --port 8000
```

- Portail demandeur : `http://127.0.0.1:8000`
- Console opérateur : `http://127.0.0.1:8000/admin`

## 2. VPS Contabo (production, recommandé)

```bash
# sur le serveur
git clone https://github.com/Hacktualiz/social-media-research-agent.git
cd social-media-research-agent
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# configuration production
cat > .env <<'EOF'
APP_ENV=production
HOST=0.0.0.0
PORT=8000
RESEARCH_PROVIDER=live
OPERATOR_KEYS=<secret-fort-32-caracteres>
SUPABASE_URL=https://<projet>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role>
WORKSPACE_DIR=/var/lib/smra/research_missions
EOF
```

Service systemd `/etc/systemd/system/smra.service` :

```ini
[Unit]
Description=Social Media Research Agent
After=network.target

[Service]
WorkingDirectory=/opt/social-media-research-agent
EnvironmentFile=/opt/social-media-research-agent/.env
ExecStart=/opt/social-media-research-agent/.venv/bin/uvicorn smra.api:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now smra
```

> `APP_ENV=production` fait **échouer le démarrage** si `OPERATOR_KEYS` est absent/trop court,
> ou si `RESEARCH_PROVIDER=live` sans Supabase (`Settings.require_production_ready`).

## 3. Vercel (démonstration / API)

`vercel.json` et `api/index.py` sont fournis. Attention : les missions écrivent sur le disque —
en serverless, utilisez Supabase pour la persistance et montez un stockage externe pour les
livrables. Vercel est adapté à la **démo API**, pas au stockage durable.

## 4. Base de données (Supabase)

Appliquer la migration :

```bash
psql "$DATABASE_URL" -f supabase/migrations/20261208000001_init_schema.sql
```

Puis insérer les opérateurs :

```sql
INSERT INTO public.operators (email) VALUES ('jaheimkouaho@gmail.com');
```

## 5. Profil Hermes + SOUL

```bash
hermes profile create smra --no-alias \
  --description "Social Media Research Agent — recherche et veille vérifiées, lecture seule."
cp SOUL.md "$LOCALAPPDATA/hermes/profiles/smra/SOUL.md"
hermes profile show smra        # doit afficher : SOUL.md: exists
```

Vérifier le chargement (jamais via une réponse de modèle) :

```bash
cd "$LOCALAPPDATA/hermes/hermes-agent"
HERMES_HOME="$LOCALAPPDATA/hermes/profiles/smra" ./venv/Scripts/python.exe -c "
from pathlib import Path
from agent.prompt_builder import load_soul_md
s = load_soul_md(home_override=Path(r'$LOCALAPPDATA/hermes/profiles/smra'))
print(len(s) if s else 0)
"
```

## 6. Vérification post-déploiement

```bash
curl -s http://<hôte>:8000/api/config
curl -s -X POST http://<hôte>:8000/api/missions \
  -H 'Content-Type: application/json' \
  -d '{"subject":"vibe coding","platforms":["linkedin","reddit"]}'
```

Le guide pas-à-pas destiné à l'équipe est généré par :

```bash
.venv/Scripts/python scripts/build_guide.py   # -> docs/SMRA_Guide_Deploiement.docx
```
