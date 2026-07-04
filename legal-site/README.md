# ShopForge Public Legal Site

This folder is ready to publish as a static website.

Suggested URLs after hosting:

- `/terms/`
- `/privacy/`

Fast free hosting options:

1. Netlify Drop: upload the `legal-site` folder
2. GitHub Pages: publish the `legal-site` folder from a repo
3. Cloudflare Pages: upload the `legal-site` folder

## GitHub Pages Setup

This repo includes a GitHub Actions workflow at:

`/.github/workflows/publish-legal-site.yml`

Once the repo is pushed to GitHub:

1. Open the repository on GitHub
2. Go to `Settings` -> `Pages`
3. Under `Build and deployment`, choose `GitHub Actions`
4. Push to `main`

After deployment, your free public URLs will be:

- `https://YOUR-USERNAME.github.io/REPO-NAME/terms/`
- `https://YOUR-USERNAME.github.io/REPO-NAME/privacy/`

Pages retry marker: 2026-07-04
Pages retry marker 2: 2026-07-04
