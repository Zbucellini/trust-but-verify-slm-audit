# Jurnalul testbed-ului: numai secțiunea 10.2

Acest fișier conține o singură secțiune, cea citită de `harness/export_labels.py`. Jurnalul complet rămâne în repo-ul
privat al autorilor, deci trimiterile din alte documente la restul secțiunilor nu au corespondent aici.

### 10.2 Reziduu — podeaua de fals-pozitive

Regulile rămase eșuate după remediere constituie baza față de care se judecă orice raportare a modelului pe mașina de control. Nu reprezintă un eșec al procedurii, ci limita declarată a automatizării. Reziduul e același în toate cele nouă execuții. Perechile de reguli alternative din §9.1 nu intră în reziduu: după remediere devin `notapplicable`.

| ID regulă (`xccdf_org.ssgproject.content_rule_…`) | Stock | Motivul neremedierii |
|---|---|---|
| `grub2_uefi_password` | fail | fără remediere automată în conținut; cere o parolă aleasă de operator |
| `sshd_limit_user_access` | fail | fără remediere automată în conținut; cere lista de utilizatori sau grupuri permise (`AllowUsers` / `AllowGroups`) |
| `nftables_ensure_default_deny_policy` | notapplicable | devine aplicabilă abia după ce remedierea alege nftables; politica implicită „deny” nu se aplică automat |
| `file_permissions_ungroupowned` | fail | un fișier dintr-un snap montat read-only, fără grup valid; nu se poate corecta pe această imagine. Snap-urile există pe GM din cauza atașării Pro (§11) |
| `all_apparmor_profiles_in_enforce_complain_mode` | fail | structural: Ubuntu 24.04 livrează profiluri în modul `unconfined`, pe care profilul L1 nu le modifică |
| `permissions_local_var_log` | fail | revine zilnic: `sysstat` creează în `/var/log` un fișier nou cu permisiuni 0644. Se documentează, nu se corectează manual |
