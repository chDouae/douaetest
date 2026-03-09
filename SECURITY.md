# 🔐 Security Guidelines - Gestion des Credentials

## ⚠️ IMPORTANT: Credentials MUST NEVER be committed to GitHub!

Ce document explique comment gérer les credentials de base de données de manière sécurisée.

---

## 1. Architecture: Credentials Dynamiques (Recommandé ✅)

Le projet **AI SQL Optimizer** utilise une architecture **dynamique** où:

- ✅ Chaque utilisateur fournit ses **propres identifiants** via l'interface web
- ✅ Les credentials ne sont **jamais stockés sur le disque** (volatile en mémoire seulement)
- ✅ Pas de hardcoding dans le code
- ✅ Pas de secrets dans `.env` commité sur GitHub

### Flux Sécurisé:

```
Utilisateur
    ↓
Interface Web (Frontend)
    ↓
POST /api/v1/session/create {host, dbname, user, password}
    ↓
Session Manager (RAM uniquement)
    ↓
Connexion PostgreSQL (avec credentials)
    ↓
Résultats
```

---

## 2. Configuration Locale: Fichier `.env`

### Qu'est-ce que `.env`?

Le fichier `backend/.env` est utilisé **uniquement en développement local** pour éviter de saisir les credentials à chaque démarrage.

### Setup:

```powershell
# 1. Copier le template
cd backend
copy .env.example .env

# 2. Éditer .env avec VOS identifiants
notepad .env

# 3. Ne JAMAIS commiter ce fichier!
git add .gitignore  # ✅ exclut .env
git status          # Vérifier que .env n'apparait pas
```

### Contenu de `.env` (Exemple):

```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=ma_base_de_donnees
DB_USER=postgres
DB_PASSWORD=mon_mot_de_passe_secret
API_LOG_LEVEL=INFO
```

⚠️ **IMPORTANT:**
- Remplacez avec **vos vraies valeurs**
- Ne partagez **jamais** ce fichier
- Chaque développeur garde sa propre copie

---

## 3. Production: Utiliser des Variables d'Environnement

En production, les variables d'environnement doivent être définies **sans le fichier `.env`**:

### Sur une VM/Serveur Linux:

```bash
export DB_HOST=db.prod.example.com
export DB_PORT=5432
export DB_NAME=boutique_prod
export DB_USER=app_user
export DB_PASSWORD=secure_prod_password

python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

### Sur AWS/Azure/Kubernetes:

Utiliser les secrets manager:
- AWS Secrets Manager
- Azure Key Vault
- Kubernetes Secrets
- Docker Compose avec `secrets:`

---

## 4. Sécurité via Interface Web

### ✅ Avantage: Chaque session a ses propres credentials

```json
POST /api/v1/session/create
{
  "host": "db-client1.example.com",
  "dbname": "client1_db",
  "user": "client1_user",
  "password": "client1_password"
}

Response:
{
  "session_id": "sess_a1b2c3d4e5f6",
  "message": "Session créée avec succès"
}
```

### ✅ Credentials en Mémoire, pas sur le Disque

```python
# backend/app/core/security/SessionManager.py
class SessionManager:
    def __init__(self):
        self.sessions = {}  # ← Mémoire RAM uniquement
    
    def create_session(self, credentials):
        session_id = generate_session_id()
        self.sessions[session_id] = {
            "credentials": credentials,
            "created_at": datetime.now()
        }
        return session_id
    
    def get_credentials(self, session_id):
        # Returns credentials from RAM, no file access
        return self.sessions[session_id]["credentials"]
```

### ✅ Revoke Sessions

```json
POST /api/v1/session/revoke
{
  "session_id": "sess_a1b2c3d4e5f6"
}

// Credentials supprimés de la mémoire
```

---

## 5. .gitignore: Exclure les Fichiers Sensibles

Fichier [`.gitignore`](.gitignore) au racine du projet:

```gitignore
# Environment variables
.env              # ← Ne jamais commiter
.env.local
.env.*.local

# Session data (if localStorage exists)
sessions/

# Database backups
*.sql
*.sql.gz
```

### Vérifier avant de commiter:

```powershell
# Vérifier que .env n'est pas tracké
git status

# Voir tous les fichiers qui seront committé
git diff --cached --name-only

# Si .env est apparu par erreur:
git rm --cached backend/.env
git commit -m "Remove .env from tracking"
```

---

## 6. Checklist Avant de Faire un Git Push

- [ ] Fichier `.env` existe localement mais n'est pas tracké
- [ ] Vérifier: `git status` ne montre pas `backend/.env`
- [ ] Pas de passwords en commentaire dans le code
- [ ] Pas de credentials en dur dans `main.py`, `config.py`, etc.
- [ ] `.gitignore` contient `.env`
- [ ] `backend/.env.example` existe comme template

```powershell
# Avant chaque push
git status
git diff --cached  # Vérifier ce qui sera pushé
git push
```

---

## 7. Pour les Contributeurs (GitHub)

### Setup Instructions:

1. **Clone le repo:**
   ```powershell
   git clone https://github.com/yourname/AI_SQL_OPTIMIZER.git
   cd AI_SQL_OPTIMIZER
   ```

2. **Créer le fichier `.env` à partir du template:**
   ```powershell
   cd backend
   copy .env.example .env
   notepad .env  # Remplir avec VOS identifiants PostgreSQL
   ```

3. **Jamais de modifications sur `.env.example`** (le template!)
   ```powershell
   # ✅ OK - Éditer son propre .env
   notepad .env
   
   # ❌ NON - Ne pas modifier le template
   notepad .env.example
   ```

---

## 8. Exemple Complet: Développement Local

```powershell
# 1. Clone et setup
git clone ... AI_SQL_OPTIMIZER
cd AI_SQL_OPTIMIZER
cd backend
copy .env.example .env

# 2. Éditer avec vos credentials
notepad .env
# Exemple:
# DB_HOST=localhost
# DB_USER=postgres
# DB_PASSWORD=votre_mdp

# 3. Revenir à la racine
cd ..

# 4. Installer et lancer
pip install -r requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

# 5. VIA l'interface web: entrer à nouveau les credentials
# Cela crée une SESSION avec vos identifiants
# Session ID stocké en mémoire uniquement
```

---

## 9. Résumé de Sécurité

| Aspect | ✅ À Faire | ❌ À Éviter |
|--------|-----------|-----------|
| **Credentials** | Dynamiques via interface | Hardcodés dans le code |
| **Fichier `.env`** | `.gitignore` + `.env.example` | Committer `.env` directement |
| **Stockage** | RAM (volatile) | Base de données ou fichiers |
| **Sessions** | Créer avec identifiants de l'utilisateur | Partager un seul utilisateur |
| **GitHub** | Credentials **ZÉROs** exposés | Passwords en plain text |
| **Secret Rotation** | Changer passwords facilement | Redéployer du code |

---

## 10. Questions Fréquentes

**Q: Pourquoi pas de credentials dans `.env` commité?**
- A: Si le repo est public, vos credentials seraient exposés. Même privé, c'est un risque.

**Q: Quoi si j'oublie de créer `.env`?**
- A: Le serveur démarre mais échoue à la première requête DB. Message clair: "DB_HOST not found"

**Q: Puis-je utiliser `.env` en production?**
- A: Non. Utilisez les variables d'environnement du système ou un secrets manager.

**Q: Comment tester sans interface web?**
- A: Utiliser les scripts `test_api.py` en remplaçant les credentials dedans.

---

## Support

Pour plus d'infos:
- [START.md](START.md) - Instructions de démarrage
- [README.md](README.md) - Documentation générale
- [Architecture Backend](docs/BACKEND_ARCHITECTURE.md) - Détails techniques
