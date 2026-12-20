# Validation status

This is a conceptual portfolio reference. No Terraform apply, cloud resource deployment, live Azure authentication, packet test or storage transaction was performed.

- Official design guidance reviewed via Microsoft Learn and Terraform provider documentation; consult linked pages for regional and changing product restrictions.
- Local static checks: run `python scripts/validate_repo.py` from the repository root to check Markdown paths, parse diagram XML, validate edge targets, compare embedded icon bytes to local assets and check PNG dimensions.
- SVGs were rendered with Inkscape for PNG export. Editable Draw.io files were generated as XML; native Draw.io editor behavior has not been tested.
- Terraform CLI was unavailable in the authoring environment. Provider schema and cloud behavior remain to be validated; CI configuration is intended to run credential-free init/validate/format checks. No passing CI run is claimed here.
- Remaining deployment gates: approved address planning and ingress/egress rules, DNS and return routes, Private Link/endpoint approval, identity and UC positive/negative tests, region availability and scoped deployment identities. Complete these in a separately authorized lab.
