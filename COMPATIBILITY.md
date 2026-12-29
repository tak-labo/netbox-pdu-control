# Compatibility

This document tracks the minimum and maximum supported NetBox versions for each release of NetBox PDU Plugin.

| Plugin Version | Minimum NetBox Version | Maximum NetBox Version |
|----------------|------------------------|------------------------|
| 0.7.0 | 4.6.0 | 4.7.99 |
| 0.4.0 – 0.6.0 | 4.6.0 | 4.6.99 |
| 0.3.0 – 0.3.6 | 4.5.0 | 4.6.99 |
| 0.1.0 – 0.2.0 | 4.5.0 | 4.5.99 |

## Notes

- This plugin requires Python 3.12 or later
- NetBox 4.7 requires PostgreSQL 15 or later with the `ltree` extension, and Redis 6.0 or later. Check these before upgrading NetBox
- If you use [netbox-secrets](https://github.com/Onemind-Services-LLC/netbox-secrets) with NetBox 4.7, upgrade it to 3.2.0 or later. netbox-secrets 3.2.0 supports NetBox 4.7.1 and later 4.7 releases
- Always test your plugin with the target NetBox version before upgrading in production
- Check the [NetBox release notes](https://docs.netbox.dev/en/stable/release-notes/) for breaking changes

## Upgrading

When upgrading NetBox or this plugin:

1. Review the NetBox release notes for any breaking changes
2. Test the upgrade in a development environment
3. Backup your database before upgrading production
4. Run database migrations: `python manage.py migrate`
5. Clear the cache: `python manage.py clearcache`
