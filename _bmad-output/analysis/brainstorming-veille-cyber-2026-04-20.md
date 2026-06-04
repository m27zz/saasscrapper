---
stepsCompleted: [1, 2, 3, 4]
session_topic: "Veille Cyber Automatisee - FreshRSS + OpenClaw"
session_goals: "Challenger epics, identifier gaps, definir MVP, explorer architecture"
techniques_used: ["Assumption Reversal", "Question Storming", "Resource Constraints", "First Principles"]
date: 2026-04-20
facilitator: Mary (Business Analyst)
user: Klm
---

# Brainstorming Session : Veille Cyber Automatisee

**Date :** 2026-04-20
**Facilitateur :** Mary (Business Analyst)
**Participant :** Klm

---

## Contexte du Projet

### Vision initiale

Systeme de veille informationnelle automatisee et intelligente combinant :
- **FreshRSS** : Collecte et centralisation des flux RSS
- **OpenClaw** : Analyse intelligente (deduplication, clustering, synthese)

### Probleme a resoudre

Surcharge informationnelle - transformer un flux massif de donnees en contenu pertinent, exploitable et accessible rapidement.

### Innovation cle

Veille hybride : continue + ponctuelle a la demande (reportee en V2 pour le MVP).

---

## Phase 1 : Assumption Reversal

### Epics challenges

| Epic | Hypothese challengee | Decision/Insight |
|------|---------------------|------------------|
| **1 - Personnalisation** | User sait quoi suivre | VALIDE - outil pour utilisateurs avertis |
| **2 - Collecte RSS** | RSS suffit | MVP oui - Explorer scraping OpenClaw post-MVP |
| **3 - Traitement IA** | IA fiable | GAP TROUVE - Ajouter fallback donnees brutes + feedback |
| **4 - Synthese** | Resume suffit | GAP TROUVE - Liens sources obligatoires + tracabilite |
| **5 - Veille hybride** | Besoin des 2 modes | CONFIRME - Hybride = differenciateur (V2) |
| **6 - Diffusion UX** | Push seulement | AJUSTEMENT - Push Telegram + Pull (dashboard V2) |
| **7 - Performance/Cout** | Cout = infra | A INVESTIGUER - Cout LLM = variable critique |

### User Stories manquantes identifiees

1. *"En tant qu'utilisateur, je veux acceder aux articles bruts non filtres afin de verifier que l'IA n'a rien rate."*
2. *"En tant qu'utilisateur, je veux corriger les erreurs de l'IA (regroupement, priorisation) afin d'ameliorer sa pertinence."*
3. *"En tant qu'utilisateur, je veux voir les sources de chaque synthese."*

---

## Phase 2 : Question Storming

### Questions techniques critiques

| # | Question | Statut |
|---|----------|--------|
| Q1 | Comment economiser les tokens si pas de plan illimite ? | Strategies identifiees |
| Q2 | Comment connecter OpenClaw et FreshRSS ? | API ou BDD |
| Q3 | Comment diriger/controler OpenClaw ? | Prompts + workflow |

### Strategies d'economie de tokens

| Strategie | Impact estime |
|-----------|---------------|
| Pre-filtrage avant IA | -50% tokens |
| Batching articles | -30% tokens |
| Cache articles traites | -40% tokens |
| Resume en 2 temps | -60% tokens |
| Modele leger pour tri | -70% tokens |

### Options de connexion FreshRSS - OpenClaw

| Methode | Description |
|---------|-------------|
| API FreshRSS | OpenClaw interroge l'API |
| Export JSON | Script d'export |
| BDD directe | Lecture SQLite/MySQL |
| Webhook | Declenchement par FreshRSS |

---

## Phase 3 : Resource Constraints - MVP Minimal

### Scope MVP

| Element | Valeur |
|---------|--------|
| **Thematique** | Cyber |
| **Sources** | ~20 flux RSS |
| **Hebergement** | Local |
| **Declenchement** | Manuel via /veille |

### Fonctionnalites MVP (GARDE)

| # | Fonctionnalite | User Story |
|---|----------------|------------|
| 1 | Config sources | Je configure mes flux RSS dans FreshRSS |
| 2 | Collecte auto | FreshRSS recupere les articles automatiquement |
| 3 | Analyse IA | OpenClaw deduplique et regroupe par sujet |
| 4 | Synthese | OpenClaw genere un resume avec liens sources |
| 5 | Diffusion | Je recois un bulletin sur Telegram via /veille |

### Fonctionnalites reportees (V2+)

| Fonctionnalite | Version |
|----------------|---------|
| Interface de config | V2 |
| Veille ponctuelle a la demande | V2 |
| Dashboard web | V2 |
| Multi-canal (Email, Signal) | V2 |
| Feedback utilisateur pour corriger l'IA | V2 |
| Scraping sites sans RSS | V3 |

### MVP en une phrase

> "Quand je tape /veille sur Telegram, je recois une synthese intelligente des articles cyber importants de mes flux RSS, regroupes par sujet avec les liens sources."

---

## Phase 4 : First Principles - Architecture Technique

### Architecture MVP

```
+--------------------------------------------------------------------+
|                    VEILLE CYBER AUTOMATISEE                        |
|                           MVP v0.1                                  |
+--------------------------------------------------------------------+
|                                                                    |
|   TELEGRAM                                                         |
|      |                                                             |
|      | /veille                                                     |
|      v                                                             |
|   OPENCLAW                                                         |
|      |                                                             |
|      +---> FreshRSS API (recupere ~20 sources cyber)               |
|      |                                                             |
|      +---> Analyse (dedup, clustering, priorisation)               |
|      |                                                             |
|      +---> Synthese (resume + liens sources)                       |
|      |                                                             |
|      +---> Stockage CSV (historique)                               |
|                                                                    |
|      v                                                             |
|   TELEGRAM                                                         |
|      Bulletin formate envoye                                       |
|                                                                    |
+--------------------------------------------------------------------+
```

### Workflow detaille

```
TOI                     TELEGRAM              OPENCLAW             FRESHRSS
 |                          |                     |                    |
 |  "/veille"               |                     |                    |
 |------------------------->|                     |                    |
 |                          |  Declenche          |                    |
 |                          |------------------->|                    |
 |                          |                     |  Recupere articles |
 |                          |                     |------------------>|
 |                          |                     |<------------------|
 |                          |                     |                    |
 |                          |                     |  Analyse + Synthese|
 |                          |                     |  (interne)         |
 |                          |<--------------------|                    |
 |  Bulletin formate        |                     |                    |
 |<-------------------------|                     |                    |
```

### Commandes Telegram

| Commande | Action | Version |
|----------|--------|---------|
| `/veille` | Genere et envoie la synthese | MVP |
| `/status` | Verifie que le systeme fonctionne | MVP |
| `/veille [sujet]` | Veille ponctuelle sur un sujet | V2 |
| `/sources` | Liste les sources actives | V2 |
| `/config` | Modifier les parametres | V2 |

### Format de stockage CSV

```csv
date,heure,sujet,synthese,sources,nb_articles
2026-04-20,09:30,"Vulnerabilite Log4j","Nouvelle faille decouverte...","url1;url2;url3",3
2026-04-20,09:30,"Ransomware LockBit","Le groupe a cible...","url4;url5",2
```

### Format de synthese

```
[SUJET REGROUPE] - Titre synthetique

Synthese en 3-5 lignes resumant les points cles
de plusieurs articles sur le meme sujet.

Sources (3 articles):
   -> [Titre article 1] - Source A
   -> [Titre article 2] - Source B
   -> [Titre article 3] - Source C
```

---

## Checklist Technique MVP

| Composant | Statut | Action |
|-----------|--------|--------|
| OpenClaw | INSTALLE | Configurer le workflow |
| FreshRSS | A FAIRE | Installer + ajouter 20 sources cyber |
| Bot Telegram | A FAIRE | Creer via BotFather |
| Connexion FreshRSS-OpenClaw | A FAIRE | API ou acces BDD |
| Stockage CSV | A FAIRE | Script de sauvegarde |

---

## User Stories MVP Finales

| # | User Story | Priorite |
|---|------------|----------|
| US1 | En tant qu'utilisateur, je tape `/veille` sur Telegram pour recevoir ma synthese | MUST |
| US2 | En tant qu'utilisateur, je recois les articles regroupes par sujet | MUST |
| US3 | En tant qu'utilisateur, je vois les liens sources pour chaque synthese | MUST |
| US4 | En tant qu'utilisateur, je tape `/status` pour verifier que le systeme fonctionne | SHOULD |
| US5 | En tant qu'admin, les syntheses sont sauvegardees en CSV | SHOULD |

---

## Roadmap

| Version | Fonctionnalites |
|---------|-----------------|
| **MVP** | `/veille` -> synthese Telegram + CSV |
| **V2** | Veille ponctuelle (`/veille ukraine`), feedback IA, dashboard |
| **V3** | Multi-canal (Email), scraping sans RSS |

---

## Decisions cles prises

1. **Utilisateurs cibles** : Utilisateurs avertis qui savent ce qu'ils veulent suivre
2. **RSS suffit pour MVP** : Scraping explore en post-MVP via OpenClaw
3. **Tracabilite totale** : Liens sources obligatoires dans chaque synthese
4. **Fallback donnees brutes** : FreshRSS reste la source de verite consultable
5. **Veille semi-auto** : Declenchement manuel via /veille (economie tokens)
6. **Canal unique MVP** : Telegram (multi-canal en V2)
7. **Stockage simple** : CSV pour l'historique

---

## Prochaines etapes

1. [ ] Installer FreshRSS en local
2. [ ] Ajouter ~20 sources RSS cyber
3. [ ] Creer le bot Telegram via BotFather
4. [ ] Explorer connexion OpenClaw <-> FreshRSS (API)
5. [ ] Configurer le workflow OpenClaw (prompts, tools)
6. [ ] Tester le flux complet /veille
7. [ ] Implementer stockage CSV

---

*Session facilitee par Mary (Business Analyst BMAD)*
*Genere le 2026-04-20*
