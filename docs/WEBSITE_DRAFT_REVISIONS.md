# Private website draft revisions

Deploy this workflow only to staging. Set `WEBSITE_BUILD_AGENT_STAGING=1` and apply the Django migrations. Supply a dedicated random `WEBSITE_DRAFT_WORKER_TOKEN` of at least 32 characters through staging's secret configuration. Scope its use to the staging draft worker. Keep it separate from the Codex credential.

Set `WEBSITE_DRAFT_WORKER_URL` on the DigitalOcean worker to the HTTPS staging admin URL ending in `/projects/websiteserviceproject/draft-worker`. Use the real admin prefix configured on staging. Add a systemd `LoadCredential=website-draft-worker-token:/path/to/private/token` directive pointing to the same token on the worker, deploy the updated scripts, and restart the staging service. Existing filesystem queue jobs continue to run through the same process.

Open the fictional website project in Django admin and follow **Private staff workspace**. Import the first draft as a ZIP with `site/index.html`, its relative assets, and `review/qa.md`. Use that draft as the starting version for the first prompt. Check the new preview and QA report, then select an older version from history or approve the current one internally. Interactive scripts are blocked in the staff visual preview. The workspace never updates customer preview links or triggers delivery.

A running revision times out after 40 minutes if the worker disappears. Its previous draft remains available. When the failed status appears, submit another prompt from the current draft if appropriate. The archive limit is 6 MB compressed and 18 MB expanded.

## Optional generated images

Set `WEBSITE_DRAFT_IMAGE_MODEL` on the staging worker to an Images API model available to the staging API project, such as `gpt-image-1.5`. The worker uses its existing `CODEX_API_KEY` and requires access to the Images API. Verify access under the staging project's spending controls before setting `WEBSITE_DRAFT_IMAGES_ENABLED=1` on Django. The staff form then offers **Generate illustrative images**. A checked request may generate up to three medium-quality WebP files. Only visual descriptions are sent to the image endpoint. The files are included in the same private draft and require staff visual review. A generation failure leaves the previous draft available.
