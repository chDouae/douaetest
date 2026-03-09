# 🚀 Comment Exécuter le Projet

## Prérequis
- Python 3.8+
- PostgreSQL 18.2 (Windows)
- Une base de données PostgreSQL créée (à votre nom)

## Étape 1: Configuration du fichier .env (OPTIONNEL 🔐)

⚠️ **SÉCURITÉ**: Cette étape est **optionnelle** et seulement pour **développement local**

### Option A: Utiliser les variables d'environnement (Recommandé pour GitHub)

L'application est **100% dynamique** - l'utilisateur entre SES PROPRES credentials via l'interface web (voir Étape 5).
**Aucune configuration préalable requise!**

### Option B: Utiliser un fichier .env (Développement local uniquement)

Si vous voulez éviter de saisir les credentials à chaque fois:

1. Naviguez dans le dossier `backend/`:
   ```powershell
   cd backend
   ```

2. Créez un fichier `.env` en copiant `.env.example`:
   ```powershell
   copy .env.example .env
   ```

3. Ouvrez `.env` et remplissez **VOS PROPRES identifiants PostgreSQL**:
   ```powershell
   notepad .env
   ```

4. Modifiez les valeurs:
   ```
   DB_HOST=localhost              # Votre host PostgreSQL
   DB_PORT=5432                   # Port PostgreSQL (défaut: 5432)
   DB_NAME=votre_base            # 👈 CHANGEZ AVEC VOTRE BASE
   DB_USER=votre_utilisateur      # 👈 CHANGEZ AVEC VOTRE USER
   DB_PASSWORD=votre_motdepasse   # 👈 CHANGEZ AVEC VOTRE PASSWORD
   ```

5. ⚠️ **IMPORTANT**: Ce fichier **NE sera JAMAIS commité** sur GitHub (voir `.gitignore`)

6. Retournez à la racine du projet:
   ```powershell
   cd ..
   ```

## Étape 2: Installation des dépendances (première fois seulement)

```powershell
cd "c:\Users\Dell Vostro 5402\Documents\stage ntt\AI_SQL_OPTIMIZER"
pip install -r requirements.txt
```

## Étape 3: Démarrer le serveur

`
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --log-level info
```

**Résultat attendu:**
```
INFO:     Uvicorn running on http://127.0.0.1:8000
INFO:     Application startup complete
```

## Étape 4: Accéder à l'interface web

Ouvrez dans votre navigateur: **http://127.0.0.1:8000**

Vous verrez l'interface web pour:
- 📊 Tester des requêtes SQL
- 📈 Analyser avec EXPLAIN/EXPLAIN ANALYZE
- 📋 Afficher les résultats et métriques

## Étape 5: Se connecter à la base de données

**⚠️ Les credentials sont DYNAMIQUES** - l'utilisateur choisit sa base de données:

1. Cliquez sur **"Se connecter"**
2. Remplissez **VOS PROPRES identifiants**:
   - **Host**: votre host PostgreSQL (ex: `localhost`)
   - **Database**: votre base de données (ex: `ma_base`)
   - **User**: votre utilisateur PostgreSQL (ex: `postgres`)
   - **Password**: votre mot de passe PostgreSQL
3. Cliquez sur **"Créer une session"**
4. Session ID s'affichera en bas

## Étape 6: Tester une requête

1. Dans l'éditeur SQL, entrez:
   ```sql
   SELECT * FROM votre_table LIMIT 10
   ```

2. Choisissez un mode:
   - **EXPLAIN** - Affiche le plan de requête (sans exécution)
   - **EXPLAIN ANALYZE** - Plan + exécution réelle
   - **Exécuter** - Affiche les résultats

3. Cliquez le bouton correspondant

## Documentation Complète

- [Architecture Backend](docs/BACKEND_ARCHITECTURE.md)
- [Endpoints API](docs/IMPLEMENTATION_SUMMARY.md) 
- [Rapport Final](docs/FINAL_REPORT.md)

## En cas de problème

### Le serveur ne démarre pas
```powershell
# Arrêter tous les processus Python
taskkill /F /IM python.exe

# Vérifier les ports disponibles
netstat -ano | findstr :8000

# Relancer
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

### Erreur de connexion base de données

✅ **VÉRIFICATIONS À FAIRE:**

1. **Vérifiez votre fichier `.env`:**
   ```powershell
   # Afficher le contenu (sans exposer les passwords)
   cat backend\.env | findstr "DB_"
   ```

2. **Vérifiez que PostgreSQL est en cours d'exécution:**
   ```powershell
   # Tester la connexion
   psql -h localhost -U postgres -d postgres -c "SELECT 1;"
   ```

3. **Vérifiez les identifiants:**
   - Confirmez que `DB_USER` existe dans PostgreSQL
   - Confirmez que `DB_PASSWORD` est correct
   - Confirmez que `DB_NAME` existe et que l'utilisateur y a accès
   - Confirmez que `DB_HOST` est accessible

4. **Redémarrez le serveur:**
   ```powershell
   # Arrêter tous les processus Python
   taskkill /F /IM python.exe
   
   # Vérifier que le fichier .env est correct
   notepad backend\.env
   
   # Relancer
   python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
   ```

### Réinitialiser l'application
```powershell
# Vider le cache
del /s __pycache__
rmdir /s /q .pytest_cache

# Relancer
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

## Tester sans interface web

```powershell
# Exécuter les tests diagnostic
python test_server_diagnostic.py

# Tester le flux API
python test_api_flow.py
```

---

**Version**: 2.0 (pg8000 + Web Interface)  
**Date**: Mars 2026  
**Drv**: pg8000 1.31.5 (Pure Python PostgreSQL Driver)
