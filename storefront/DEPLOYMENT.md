# DealVault storefront

This folder is the source for the Vercel `dealvault` project at dealvault.us. The repository root remains the source for DealVault Guides.

Product links remain disabled pending affiliate approval. Review disclosures and current prices before enabling links.

## Cloudflare Pages (from January 2027)

- Project `dealvault`: connect GitHub repo `amaire78/dealvault`, production branch `main`, framework preset None, no build command, build output directory `storefront`. Custom domains: `dealvault.us` and `www.dealvault.us`.
- Project `dealvault-blog`: same repo and branch, no build command, build output directory `/`. Custom domain: `blog.dealvault.us`.
- Short links live in `storefront/_redirects`, written by `scripts/render_deals.py` together with `storefront/vercel.json`. Never edit either by hand.
