# Guide d'installation

Ce guide est volontairement détaillé pour les utilisateurs sans expérience
en ligne de commande. Si tu es à l'aise avec un terminal, le `README.md` à
la racine suffit.

---

## Avant de commencer

Tu dois avoir reçu :

1. **Le dossier du projet** (ce dépôt), sur clé USB, partage réseau ou
   téléchargé depuis GitHub/GitLab.
2. **Les données SST** : un dossier `SST_1985_2025/` contenant ~490 fichiers
   `.nc` (sur la même clé USB ou un partage séparé).

---

## Étape 1 — Placer le projet sur ta machine

1. Copie le dossier du projet où tu veux (ex. `~/Documents/Projet_Climat`
   sur Mac, ou `C:\Users\<toi>\Documents\Projet_Climat` sur Windows).
2. Ouvre le dossier dans le Finder (Mac) ou l'Explorateur (Windows).

## Étape 2 — Placer les données

1. Repère le dossier `data/` à l'intérieur du projet.
2. Copie / colle ton dossier `SST_1985_2025/` à l'intérieur de `data/`.

L'arborescence finale doit ressembler à :

```
Projet_Climat/
├── data/
│   └── SST_1985_2025/
│       ├── SST_1985_01.nc
│       └── …
├── platform/
├── scripts/
└── …
```

> **Variante** : si tu préfères garder ton dossier `SST_1985_2025/` à la
> racine (à côté de `platform/`), ça marche aussi — la plateforme détecte
> les deux emplacements.

## Étape 3 — Lancer le setup

### macOS

1. Ouvre le **Terminal** (Spotlight → `Terminal`).
2. Tape `cd ` (avec l'espace), puis **glisse-dépose** le dossier
   `Projet_Climat` dans le terminal et appuie sur Entrée.
3. Tape : `./scripts/setup.sh` puis Entrée.

Le script télécharge tout ce qu'il faut (Python, dépendances). **Compte
2–5 minutes** la première fois. À la fin, tu vois `Setup terminé`.

### Windows

1. Ouvre le dossier `scripts/` dans l'Explorateur.
2. **Double-clic** sur `setup.bat`.
3. Une fenêtre noire s'ouvre — laisse-la travailler. Compte 2–5 minutes.
4. Quand tu vois `Setup termine`, appuie sur n'importe quelle touche.

## Étape 4 — Lancer la plateforme

### macOS

Dans le même Terminal : `./scripts/start.sh` puis Entrée.

### Windows

Dans le dossier `scripts/` : **double-clic** sur `start.bat`.

Dans les deux cas, ton navigateur s'ouvre automatiquement sur
**http://localhost:8501**. C'est l'app.

Pour arrêter : ferme la fenêtre Terminal / l'invite de commandes
(ou Ctrl+C dedans).

---

## Problèmes courants

### « curl: command not found » (Windows)

Tu es sur une ancienne version de Windows. Installe Windows 10/11 à jour
ou installe manuellement `uv` : suis https://docs.astral.sh/uv/

### Le navigateur ne s'ouvre pas

C'est juste l'ouverture auto qui a échoué. L'app tourne quand même —
ouvre ton navigateur et va sur http://localhost:8501.

### « Aucune donnée SST détectée »

Vérifie que tu as bien copié le dossier `SST_1985_2025/` à l'intérieur de
`data/` (et non à côté). Les fichiers doivent s'appeler `SST_1985_01.nc`,
`SST_1985_02.nc`, etc.

### Le script setup est très lent au premier lancement

Normal — uv télécharge Python (~30 Mo) et les dépendances scientifiques
(~500 Mo cumulés). Une fois fait, ça ne sera plus jamais aussi long.

### Mettre à jour la plateforme

Si tu reçois une nouvelle version du dossier, remplace le dossier
`platform/` par celui de la nouvelle version, puis relance
`./scripts/setup.sh` (ou `setup.bat`). Les données et `.venv/` sont
conservés.
