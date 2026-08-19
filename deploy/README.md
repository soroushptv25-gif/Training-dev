# Running the stack

A Docker Compose setup for developing and demoing the Training & Development
module on Odoo 17.

Nothing here carries a credential. `docker-compose.yml` reads the database
user and password from a `.env` file, and `odoo.conf` — which holds the master
password — is gitignored. Both have `.example` templates.

## Layout

This repository *is* the module, so it belongs inside an addons folder. Set up
a working directory like this:

```
odoo17/
├── docker-compose.yml      ← copy from deploy/
├── .env                    ← copy from deploy/.env.example, then edit
├── config/
│   └── odoo.conf           ← copy from deploy/odoo.conf.example, then edit
└── addons/
    └── hr_training/        ← this repository
```

```bash
mkdir -p odoo17/config odoo17/addons && cd odoo17
git clone https://github.com/soroushptv25-gif/Training-dev.git addons/hr_training
cp addons/hr_training/deploy/docker-compose.yml .
cp addons/hr_training/deploy/.env.example .env
cp addons/hr_training/deploy/odoo.conf.example config/odoo.conf
```

Then edit `.env` and `config/odoo.conf` — the database user and password must
match in both, and `admin_passwd` must be set to something real.

## Start it

```bash
docker compose up -d
```

Odoo comes up on **http://localhost:8169** (offset from the default 8069 so it
can run alongside another instance).

Create a database, then install **Training & Development** from Apps. Tick
*Load demonstration data* if you want the module's sample records — five of
each master record plus enough transactions to make every tab meaningful.

## Useful commands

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

## Odoo Enterprise

The module depends only on Community modules — `hr`, `hr_skills`, `survey`,
`mail`, `web` — so it runs on a plain Odoo 17.

Enterprise source is licensed and is **not** distributed here. If you hold a
licence, put it in `enterprise_addons/`, uncomment that volume in
`docker-compose.yml`, and put `/mnt/enterprise` first in `addons_path`.

## Note on assets

After editing SCSS or JavaScript, restarting the container is not always
enough — the server can keep serving a cached bundle. If a style change does
not appear, clear the compiled bundles and restart:

```sql
DELETE FROM ir_attachment WHERE name LIKE 'web.assets%';
```
