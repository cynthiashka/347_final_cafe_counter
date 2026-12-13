# ☕ Coffee Counter – Module 347

### *Application **scientifique** qui compte le nombre de cafés nécessaires pour maîtriser Docker. (Le compteur est stocké dans une base de données Redis.)*

## 1. Fonctionnalités de l'application

- **Intro animée au défilement** : en faisant défiler la page, le titre s'efface, la dernière ligne du faux `requirements.txt` s'allume, le fichier zoome puis se floute, et la carte de la baleine monte à sa place. Animations 100 % CSS (`animation-timeline`), sans bibliothèque JavaScript, désactivées si le système demande de réduire les animations.
- **Compteur de cafés** : la page d'accueil affiche le nombre de « doses » stockées dans Redis. Recharger la page **ne modifie pas** le compteur.
- **Donner un café à la baleine** : on glisse la tasse sur la baleine (ou on clique sur la tasse). Le compteur augmente de 1 (requête `POST /api/brew`) et la page se met à jour sans être rechargée.
- **Baleine qui se réveille… puis qui en fait trop** : son visage, son jet d'eau, ses mouvements et sa bulle changent selon le nombre de cafés :

  | Cafés | Humeur |
  | :--- | :--- |
  | 0 | 😴 Dort profondément |
  | 1 | 🥱 Somnole |
  | 2 | 😒 Lasse |
  | 3 | 🫩 Convaincue |
  | 4 | 🫪 Réveillée |
  | 5 | 😐 Intéressée |
  | 6 | 🙂 Contente |
  | 7 | 😅 En pleine forme |
  | 8 | 🤯 Se remet en question |
  | 9 | 🥲 Soulagée |
  | 10 | 😄 En pleine forme |
  | 11 | 🤩 Hyperactive |
  | 12 | 😵‍💫 Survoltée |
  | 13 | 🤪 Euphorique |
  | 14 | 💓 Palpitations |
  | 15 | 🥶 Tremblements |
  | 16 | 🌀 Surdose de caféine |
  | 17 | ⚠️ Unhealthy |
  | 18 et plus | 💀 Exited (137) : la baleine meurt, la tasse et la sieste sont bloquées |

- **Bouton « Faire une sieste »** : remet le compteur à 0 dans Redis (requête `POST /api/nap`) et la baleine se rendort.
- **Bouton « Reboot (system prune & rebuild) »** : affiche une fausse console (`docker compose down`, `docker system prune -af`, `docker compose up --build`), puis remet le compteur à 0 (requête `POST /api/reboot`) et la baleine renaît. C'est le seul bouton disponible quand la baleine est morte. Aucune vraie commande Docker n'est exécutée : c'est une animation.
- **Affichage selon l'environnement** : couleur, badge et panneau d'informations différents en DEV et en PROD (voir section 4).
- **Résistance aux pannes** : si Redis est injoignable, la page s'affiche quand même avec un message d'avertissement, et l'API répond `503`.

## 2. Architecture

### Technologies

| Couche | Technologie |
| :--- | :--- |
| Front | HTML / CSS / JavaScript, baleine dessinée en SVG (généré par Flask via un template Jinja2) |
| Back | Python 3.11 + Flask 3.0 |
| Base de données | Redis 7 (clé `cafes`) |

### Architecture Docker

| Conteneur (service) | Image | Port (hôte → conteneur) | Volume | Rôle |
| :--- | :--- | :--- | :--- | :--- |
| `web` (DEV) | `cynthiashka/cafe-counter:dev` (construite localement depuis le `Dockerfile`) | `5000 → 5000` | `./app:/code` | Application Flask |
| `web` (PROD) | `cynthiashka/cafe-counter:1.0.0` (téléchargée depuis Docker Hub) | `8080 → 5000` | aucun | Application Flask |
| `redis-db` | `redis:7-alpine` (image officielle, non republiée) | non exposé | aucun | Stockage du compteur |

Les deux conteneurs communiquent par le **réseau créé automatiquement** par Docker Compose : l'application se connecte à Redis avec le nom de service `redis-db` sur le port `6379`.

### Organisation des fichiers compose

La configuration est découpée en **un fichier de base et un fichier par environnement**. Les deux fichiers sont fusionnés par Docker Compose *dans l'ordre donné en ligne de commande* (les fichiers suivants complètent ou remplacent le précédent).

| Fichier | Contenu | Utilisable seul ? |
| :--- | :--- | :--- |
| `compose.yaml` | Ce qui est commun aux deux environnements : le service `redis-db` et la dépendance `web → redis-db` | Non, volontairement : `web` n'y a ni image ni build, ce qui oblige à choisir un environnement |
| `compose.dev.yaml` | Build local, tag `:dev`, port 5000, `APP_ENV=DEV`, `DEBUG=true`, volume `./app:/code` | Non, toujours combiné avec `compose.yaml` |
| `compose.prod.yaml` | Image versionnée `:1.0.0` tirée de Docker Hub, port 8080, `APP_ENV=PROD`, `DEBUG=false` | Non, toujours combiné avec `compose.yaml` |

> ⚠️ Avec `-f`, Docker Compose charge **uniquement** les fichiers listés. Il faut donc toujours indiquer `compose.yaml` en premier, puis le fichier de l'environnement. En cas de doute, `docker compose -f compose.yaml -f compose.dev.yaml config` affiche la configuration fusionnée.

Le `Dockerfile` n'a qu'une seule étape : l'image est identique en DEV et en PROD. Toutes les différences entre les environnements relèvent de la configuration d'exécution (variables, volume, port) et sont donc gérées par les fichiers compose.

### Routes de l'application

| Route | Méthode | Rôle |
| :--- | :--- | :--- |
| `/` | GET | Affiche la page et lit le compteur (sans le modifier) |
| `/api/brew` | POST | Ajoute 1 café au compteur |
| `/api/nap` | POST | Remet le compteur à 0 |
| `/api/reboot` | POST | Remet le compteur à 0 après l'animation de reboot |

### Fichiers du projet

```
docker-cafe-counter/
├── app/
│   ├── app.py              # Application Flask
│   └── requirements.txt    # Dépendances Python épinglées (flask, redis)
├── Dockerfile              # Construction de l'image de l'application (une seule étape)
├── .dockerignore           # Fichiers exclus du contexte de build
├── compose.yaml            # Base commune (redis-db, dépendances)
├── compose.dev.yaml        # Surcharge pour l'environnement de développement
├── compose.prod.yaml       # Surcharge pour l'environnement de production
└── README.md
```

## 3. Installation et exécution

### Prérequis

- Docker Desktop (testé sur Windows 11, processeur Intel x86_64)
- Le dépôt cloné ou le fichier .zip décompressé

### Lancer les environnements côte à côte

DEV et PROD se trouvent dans le même dossier et peuvent tourner en même temps. Chaque fichier déclare son propre nom de projet avec la clé `name:` en haut, donc l'option `-p` n'est pas nécessaire.

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
docker compose -f compose.yaml -f compose.prod.yaml up -d
```

### Accéder aux interfaces web

- DEV : `http://localhost:5000`
- PROD : `http://localhost:8080`

Chaque projet a son propre Redis : les compteurs DEV et PROD sont indépendants.

### Arrêter un environnement

Utiliser `down` avec **les mêmes fichiers** que le `up` correspondant :

```bash
docker compose -f compose.yaml -f compose.dev.yaml down
docker compose -f compose.yaml -f compose.prod.yaml down
```

### Lire le compteur dans Redis

Aucun compte n'est nécessaire : l'application n'a pas d'authentification et Redis n'a pas de mot de passe. Pour lire le compteur directement dans la base :

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec redis-db redis-cli GET cafes
```

(Pour la PROD, remplacer `compose.dev.yaml` par `compose.prod.yaml`.)

### Dépannage et redémarrage

#### Redémarrer proprement

Si un environnement se comporte bizarrement, l'arrêter puis le relancer. `--remove-orphans` supprime aussi les conteneurs qui ne sont plus dans le fichier :

```bash
docker compose -f compose.yaml -f compose.dev.yaml down --remove-orphans
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

#### Lire les logs

Pour voir ce que l'application affiche :

```bash
docker compose -f compose.yaml -f compose.dev.yaml logs -f web
```

#### Reconstruire l'image (DEV)

Après un changement dans le `Dockerfile` ou `requirements.txt` :

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
```

#### Erreurs courantes

**Le port est déjà utilisé** (`Bind for 0.0.0.0:8080 failed: port is already allocated`)
Un autre conteneur ou programme occupe le port. Regarder ce qui tourne :

```bash
docker ps
netstat -ano | findstr :8080
```

Soit arrêter le conteneur en cause, soit changer le port publié dans le fichier `compose.*.yaml` concerné. (`netstat ... findstr` est une commande Windows ; sous macOS ou Linux, utiliser `lsof -i :8080`.)

**Un environnement en remplace un autre**
Vérifier que chaque fichier a bien sa clé `name:` en haut, et qu'elle n'est pas indentée :

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

La première ligne doit afficher `name: <nom du projet>`.

**`services.name must be a mapping`**
La clé `name:` est indentée sous `services:`. Elle doit être tout en haut du fichier, à la colonne 0.

**`service "web" has neither an image nor a build context`**
Le fichier `compose.yaml` ne fonctionne pas seul : il faut le combiner avec `compose.dev.yaml` ou `compose.prod.yaml`, qui fournissent soit le `build`, soit l'`image`.

**Redis injoignable** (message « Redis est injoignable » dans l'interface)
Vérifier que le service `redis-db` tourne dans le projet :

```bash
docker compose -f compose.yaml -f compose.prod.yaml ps
```

**Vérifier ce qui tourne**

```bash
docker compose ls
docker ps
```

## 4. Les 2 environnements et leurs différences

| Caractéristique | Développement (`compose.yaml` + `compose.dev.yaml`) | Production (`compose.yaml` + `compose.prod.yaml`) |
| :--- | :--- | :--- |
| **Origine de l'image** | Construite localement depuis le `Dockerfile` (`build: .`) | Image versionnée `:1.0.0` téléchargée depuis Docker Hub, aucun build |
| **Chargement du code** | Volume monté `./app:/code` : il masque le code copié dans l'image, le code est modifiable depuis le PC | Code figé dans l'image Docker, aucun volume |
| **Variables & logs** | `APP_ENV=DEV`, `DEBUG=true` : logs détaillés à chaque requête, rechargement automatique | `APP_ENV=PROD`, `DEBUG=false` : aucun log de requête |
| **Affichage** | Accent rouge (badge, compteur, halo), badge « MODE DÉVELOPPEMENT », panneau « DEBUG TELEMETRY » | Accent vert (badge, compteur, halo), badge « MODE PRODUCTION », panneau « CLUSTER NODE » |
| **Port** | http://localhost:5000 | http://localhost:8080 |

### Vérification 1 : chargement du code

**En DEV**
1. Lancer l'environnement DEV et ouvrir http://localhost:5000.
2. Dans `app/app.py`, modifier un texte visible, par exemple le titre `Le café n’est pas une addiction.`, puis enregistrer.
3. Le terminal affiche `* Detected change in '/code/app.py', reloading`.
4. Rafraîchir la page : le nouveau texte apparaît **sans reconstruire ni relancer le conteneur**.

**En PROD**
1. Lancer l'environnement PROD et ouvrir http://localhost:8080.
2. Faire la même modification dans `app/app.py`.
3. Rafraîchir la page : **rien ne change**, car le code est figé dans l'image `cynthiashka/cafe-counter:1.0.0` et aucun volume n'est monté.

### Vérification 2 : variables d'environnement et logs

**En DEV**, chaque rafraîchissement, café, sieste ou reboot affiche dans le terminal :

```
DEBUG:app:Requête reçue ! GET / | Conteneur=... | Compteur=...
DEBUG:app:Requête reçue ! POST /api/brew | Total=... | Latence Redis=...ms
DEBUG:app:Requête reçue ! POST /api/nap | Compteur remis à 0 | Latence Redis=...ms
DEBUG:app:Requête reçue ! POST /api/reboot | Baleine reconstruite, compteur remis à 0 | Latence Redis=...ms
```

La page affiche aussi le panneau « DEBUG TELEMETRY » (nom du conteneur, temps de lecture Redis, volume monté).

**En PROD**, après les messages de démarrage, **aucun log n'apparaît** quand on rafraîchit la page, donne un café, fait une sieste ou un reboot. Pour suivre les logs du conteneur lancé en arrière-plan :

```bash
docker compose -f compose.yaml -f compose.prod.yaml logs -f web
```

La page affiche « MODE PRODUCTION » et le panneau « CLUSTER NODE ».

On peut aussi vérifier les variables directement dans le conteneur :

```bash
docker compose -f compose.yaml -f compose.dev.yaml  exec web env | grep -E "APP_ENV|DEBUG"
docker compose -f compose.yaml -f compose.prod.yaml exec web env | grep -E "APP_ENV|DEBUG"
```

(Sous PowerShell, remplacer `grep -E "APP_ENV|DEBUG"` par `findstr "APP_ENV DEBUG"`.)

## 5. Partage sur Docker Hub

Dépôt public : https://hub.docker.com/r/cynthiashka/cafe-counter

| Tag | Rôle | Modifiable ? | Commande |
| :--- | :--- | :--- | :--- |
| `1.0.0` | Version de production, **référencée par `compose.prod.yaml`** | Non, une version publiée n'est jamais réécrite | `docker pull cynthiashka/cafe-counter:1.0.0` |
| `prod` | Alias vers la dernière version de production | Oui, déplacé à chaque nouvelle version | `docker pull cynthiashka/cafe-counter:prod` |
| `dev` | Image de développement partagée | Oui | `docker pull cynthiashka/cafe-counter:dev` |

**Pourquoi garder à la fois `1.0.0` et `prod` ?** Les deux tags désignent la même image, mais ils n'ont pas le même rôle :

- **`1.0.0` est destiné aux machines.** Il ne change jamais, donc `compose.prod.yaml` déploie toujours exactement la même image. Revenir en arrière consiste simplement à remettre un ancien numéro de version.
- **`prod` est destiné aux personnes.** C'est un alias pratique pour récupérer « la production actuelle » sans connaître le numéro de version (`docker pull cynthiashka/cafe-counter:prod`). Comme il est déplacé à chaque nouvelle version, deux `pull` à des dates différentes peuvent donner deux images différentes. C'est pourquoi le fichier de déploiement ne l'utilise pas.

Seule l'image de l'application est publiée. Redis utilise l'image officielle `redis:7-alpine`, référencée directement.

### Construire et publier les images

Les images sont construites et publiées à la main (le fichier `compose.prod.yaml` ne contient pas de `build:` : il se contente de télécharger l'image).

```bash
docker login
docker build -t cynthiashka/cafe-counter:1.0.0 -t cynthiashka/cafe-counter:prod -t cynthiashka/cafe-counter:dev .
docker push cynthiashka/cafe-counter:1.0.0
docker push cynthiashka/cafe-counter:prod
docker push cynthiashka/cafe-counter:dev
```

Les trois tags désignent la même image, construite depuis le même `Dockerfile`. La différence entre les environnements vient uniquement des fichiers compose (variables d'environnement, volume et port).

### Publier une nouvelle version ou revenir en arrière

1. Construire avec un nouveau numéro, par exemple `-t cynthiashka/cafe-counter:1.0.1 -t cynthiashka/cafe-counter:prod`, puis pousser les deux tags.
2. Dans `compose.prod.yaml`, remplacer `:1.0.0` par `:1.0.1`.
3. Relancer : `docker compose -f compose.yaml -f compose.prod.yaml up -d`.

Pour revenir en arrière, remettre l'ancien numéro de version dans `compose.prod.yaml` et relancer la même commande.

## 6. Crédits et sources

### Design

- Couleurs et polices inspirées de la charte graphique Docker 2026 (palette Base, Ether, Air, Trigger, Flux ; polices DM Sans et DM Mono). La baleine est un personnage original, ce n'est pas le logo Docker.

### Cours

- V. Getaz, **Module 347** (EPSIC) : supports de cours 00 Bienvenue, 01 Introduction, 02 Docker premiers pas, 03 Interagir avec un conteneur, 04 Dockerfile, 05 Images, 06 Volumes, 07 Environnements, ainsi que les cheat sheets et exercices associés.

### Assistance par intelligence artificielle

- **Claude** (Anthropic, modèles Claude Opus 5.5 et Claude Haiku 5.5), utilisé comme coach et assistant entre le 13 et le 28 novembre 2026 pour :
  - préparer l'examen (examen d'entraînement à partir des supports du cours) ;
  - expliquer le fonctionnement d'un fichier Compose ;
  - relire et corriger `app.py` (logique du compteur, gestion des pannes Redis, échappement HTML, mode debug limité au DEV) ;
  - comparer Dockerfile multi-étapes et fichiers Compose, puis réorganiser la configuration en `compose.yaml` + surcharges DEV/PROD, avec image versionnée ;
  - relire et mettre à jour ce README.

  Les choix d'architecture ont été discutés et validés par l'autrice. Les fichiers ont été relus et testés avant d'être rendus.

### Documentation consultée

**Docker : construction des images**
- [Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Writing a Dockerfile](https://docs.docker.com/get-started/docker-concepts/building-images/writing-a-dockerfile/)
- [Docker Hub : image officielle python](https://hub.docker.com/_/python)
- [docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/)

**Docker Compose**
- [Compose file reference](https://docs.docker.com/reference/compose-file/)
- [Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/)
- [Services top-level element](https://docs.docker.com/reference/compose-file/services/)
- [Compose Build Specification](https://docs.docker.com/reference/compose-file/build/)
- [How Compose works (nom de fichier par défaut)](https://docs.docker.com/compose/intro/compose-application-model/)
- [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [docker compose (options `-f` et `-p`)](https://github.com/docker/compose/blob/e105f165277251cc348176ba7bb08b2842ea7d79/docs/reference/docker_compose.yaml)
- [docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)

**Docker : stockage**
- [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)

**Flask et Redis**
- [Flask : Debugging Application Errors](https://flask.palletsprojects.com/debugging/)
- [Flask : Templates (autoescaping)](https://flask.palletsprojects.com/templating/)
- [Flask : Deploying to Production](https://flask.palletsprojects.com/deploying/)
- [Flask : Deploy to Production (tutoriel)](https://flask.palletsprojects.com/en/2.0.x/tutorial/deploy/)
- [Redis : Error handling in redis-py](https://redis.io/docs/latest/develop/clients/redis-py/error-handling/)
- [Semgrep : Prevent XSS for Flask](https://semgrep.dev/docs/cheat-sheets/flask-xss)

**Méthodologie**
- [The Twelve-Factor App : V. Build, release, run](https://12factor.net/build-release-run)