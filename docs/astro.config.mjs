// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

// Sito della documentazione di MCDX JAM Suite: inglese (radice) e italiano (/it/)
export default defineConfig({
  site: process.env.SITE_URL || 'https://docs.mcdx.dev',
  integrations: [
    starlight({
      title: 'MCDX',
      description: 'MCDX JAM Suite: one VPS for many WordPress and static sites, managed from the command line.',
      defaultLocale: 'root',
      locales: {
        root: { label: 'English', lang: 'en' },
        it: { label: 'Italiano', lang: 'it' },
      },
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/memcodex/mcdx' }],
      editLink: { baseUrl: 'https://github.com/memcodex/mcdx/edit/main/docs/' },
      customCss: ['./src/styles/mcdx.css'],
      components: { Footer: './src/components/Footer.astro' },
      lastUpdated: true,
      sidebar: [
        { label: 'Getting started', translations: { it: 'Per iniziare' }, items: [{ autogenerate: { directory: 'start' } }] },
        { label: 'Tutorials', translations: { it: 'Tutorial' }, items: [{ autogenerate: { directory: 'tutorials' } }] },
        { label: 'MCDX Server', items: [{ autogenerate: { directory: 'server' } }] },
        { label: 'MCDX Sites', items: [{ autogenerate: { directory: 'sites' } }] },
        { label: 'MCDX Pages', items: [{ autogenerate: { directory: 'pages' } }] },
        { label: 'Reference', translations: { it: 'Riferimento' }, items: [{ autogenerate: { directory: 'reference' } }] },
      ],
    }),
  ],
});
