---
title: Introduction
description: What MCDX is and who it is for.
sidebar:
  order: 1
---

MCDX turns any VPS into a multi-site server managed with a single command, `mcdx`.
WordPress stays where it is useful, for writing content; visitors get fast static pages that are hard to attack.

It is made for agencies, freelancers and developers who look after content sites.

## The three parts

| Part | What it does |
| --- | --- |
| **MCDX Server** | sites, WordPress, PHP, HTTPS, access control, backups, email, forms |
| **MCDX Sites** | static copies, themes generated from HTML templates, MCDX Mood, publishing from your computer |
| **MCDX Pages** | template sections as Gutenberg blocks |

## How a site works

1. You write in WordPress on a protected address (for example `cms.example.com`).
2. MCDX publishes a static copy on the public address (`example.com`).
3. The static copy is served by the server, by Cloudflare or by an S3 bucket.
