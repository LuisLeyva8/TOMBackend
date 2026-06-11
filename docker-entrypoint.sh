#!/bin/bash
set -e

# Fix Apache MPM conflict — runs at container start, before Apache loads
find /etc/apache2/mods-enabled/ -name 'mpm_*' -delete 2>/dev/null || true
grep -rl "LoadModule mpm_" /etc/apache2/ 2>/dev/null | xargs -r sed -i '/LoadModule mpm_/d'
ln -sf /etc/apache2/mods-available/mpm_prefork.load /etc/apache2/mods-enabled/mpm_prefork.load
[ -f /etc/apache2/mods-available/mpm_prefork.conf ] && \
    ln -sf /etc/apache2/mods-available/mpm_prefork.conf /etc/apache2/mods-enabled/mpm_prefork.conf

exec apache2-foreground "$@"
