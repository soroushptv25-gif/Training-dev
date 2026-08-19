# Training & Development — Odoo 17 workspace

A ready-to-run Odoo 17 development stack with the **Training & Development**
(`hr_training`) module already in place.

Clone it and start it. There is nothing to move around: the module already sits
in `addons/hr_training`, which is where Odoo needs it.

```
.
├── docker-compose.yml         # Postgres 16 + Odoo 17
├── .env.example               # database credentials -> copy to .env
├── config/
│   └── odoo.conf.example      # Odoo config -> copy to config/odoo.conf
└── addons/
    └── hr_training/           # the module
```

## Quick start

```bash
git clone https://github.com/soroushptv25-gif/Training-dev.git odoo17
cd odoo17
cp .env.example .env
cp config/odoo.conf.example config/odoo.conf
```

Edit both files: the database user and password must match, and set a real
`admin_passwd`. Then:

```bash
docker compose up -d
```

Odoo comes up on **http://localhost:8169** — offset from the default 8069 so it
can run beside another instance.

Create a database, then install **Training & Development** from Apps. Tick
*Load demonstration data* to get the module's sample records: five of each
master record plus enough transactions to make every tab meaningful.

## What the module does

Corporate training end to end — what people need, what you schedule, who turned
up, what they scored, what certificate they hold, and what it cost. Needs
assessment, approval, planning, sessions, attendance, certificates with expiry
alerts, skills and gaps, evaluations, budget, and a role-aware workspace.

Full documentation is in **[addons/hr_training/README.md](addons/hr_training/README.md)**,
with deeper material under `addons/hr_training/docs/`.

Online learning (LMS) is deliberately out of scope.

## Everyday commands

```bash
docker compose logs -f odoo          # follow the log
docker restart odoo17                # after changing views, Python or assets
docker compose down                  # stop, keeping the volumes
```

Run the test suite:

```bash
docker exec odoo17 odoo -c /etc/odoo/odoo.conf -d YOUR_DB \
  -u hr_training --test-enable --test-tags /hr_training --stop-after-init
```

If a style change does not show up, the server may still be serving a cached
asset bundle. Clear the compiled bundles and restart:

```sql
DELETE FROM ir_attachment WHERE name LIKE 'web.assets%';
```

## Credentials

Nothing credential-bearing is committed. `docker-compose.yml` reads the database
user and password from `.env`, and `config/odoo.conf` — which holds the master
password — is gitignored. Both ship as `.example` templates.

## Odoo Enterprise

The module depends only on Community modules (`hr`, `hr_skills`, `survey`,
`mail`, `web`), so a plain Odoo 17 is enough.

Enterprise source is licensed and is **not** distributed here. If you hold a
licence, put it in `enterprise_addons/` (gitignored), uncomment that volume in
`docker-compose.yml`, and put `/mnt/enterprise` first in `addons_path`.
