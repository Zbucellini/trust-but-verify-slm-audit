# Runbook — Construcția testbed-ului Class A

**Țintă:** `ctrl-hardened` + `tgt-defective`, Ubuntu Server 24.04.5 LTS, VMware Workstation Pro 26H1
**Gazdă:** Acer Nitro 5, Windows 11, 8 GB RAM, i5-9300H
**Platformă de audit:** Raspberry Pi 5 (`CZ-2327`), Debian 13
**Versiune runbook:** 2.1 · 2026-11-19 — Fazele 8–9 aliniate la clonarea efectivă (rețeaua host-only până la Faza 10, hostname-uri neutre, fără `netplan apply` prin SSH). Abaterile de la versiunile anterioare sunt în anexa din `testbed-provenance.md`.

---

## Principiul care guvernează tot documentul

Cele două VM-uri trebuie să fie **identice bit cu bit până la momentul injecției**, cu excepția identității de mașină (hostname, machine-id, chei SSH host, MAC). Orice altă diferență e un confound care îți invalidează controlul fals-pozitiv.

De aceea nu construiești două mașini. Construiești **una singură** — golden master-ul — o hardenzi, și abia apoi o clonezi de două ori.

```
ISO verificat
    ↓
<IMAGE_HOST> (instalare, cheie SSH)
    ↓ snapshot GM-clean ────────────→ [punct de control: pachete la instalare]
    ↓ Ubuntu Pro + USG + Lynis ─────→ [instrumentație]
    ↓ înghețarea nivelului de patch
    ↓ baseline stock pe trei brațe
    ↓ snapshot PRE-HARDENING ───────→ [punct de revenire pentru hardening]
    ↓ usg fix cis_level1_server
    ↓ baseline post-hardening, curățenie
    ↓ snapshot GM-hardened ─────────→ [export OVA, arhivă]
    ↓
    ├── clonă completă → ctrl-hardened  → snapshot CTRL-BASELINE
    └── clonă completă → tgt-defective  → snapshot TGT-PREINJECT → TGT-PREINJECT-V30 (placa pe VMnet2, 10.0)
                                        → injecție manifest
                                        → snapshot TGT-DEFECTIVE-v1
```

---

## Reguli valabile în tot documentul

1. **Comenzi cu `sudo` în față, niciodată dintr-un shell root** (`sudo su`). Sub root, `~` înseamnă `/root`, nu `/home/coszbu`, iar fișierele ajung unde nu le cauți.
2. **Tot ce pleacă de pe VM trece prin `~/export`**, cu `chown` înainte de `scp`. `/var/lib/usg/` și `/var/log/` nu sunt citibile de utilizatorul obișnuit.
3. **Înainte de orice `scp`, `ls -la ~/export`.** Un fișier de 0 bytes sau două fișiere de aceeași dimensiune care ar trebui să difere arată un pas care n-a rulat.
4. **De la Faza 6 până la `GM-hardened`, starea de pachete rămâne fixă între măsurători.** După fiecare pornire, primul lucru e oprirea timerelor apt (6.0). În Faza 7, VM-ul pornește cu placa de rețea deconectată (7.0).
5. **Condițiile fiecărei măsurători se salvează ca artefact**: platformă, oră, versiune de unealtă, interfață de rețea. Nu se reconstituie din memorie.
6. **Artefactele și documentele ajung în repo imediat**, în `D:\Projects\Thesis\`, cu commit. Un fișier care există doar în VM sau doar într-o conversație nu e arhivat.
7. **Timpii se măsoară după o rulare de încălzire, ca mediană pe trei rulări, cu gazda în repaus.** Memoria maximă e metrica de cost robustă; durata variază cu starea cache-ului.
8. **Comenzile se copiază cu apostrof drept.** Ghilimelele „inteligente" preluate dintr-un chat opresc expandarea lui `~` și a variabilelor.

---

## Buget de timp

| Fază | Durată | Se poate întrerupe? |
|---|---|---|
| 0 — Pregătire gazdă | 30 min + reboot-uri | da |
| 1 — ISO + verificare | 30–60 min (descărcare) | da |
| 2 — Rețea virtuală | 10 min | da |
| 3 — Creare VM | 15 min | da |
| 4 — Instalare | 35 min | nu, odată pornită |
| 5 — Config bază + GM-clean | 30 min | da |
| 6 — Instrumentație, înghețare, baseline stock | 60–90 min | da |
| 7 — Hardening + GM-hardened | **150–210 min** | nu, cât rulează `usg fix` |
| 8 — Segmentare rețea + clona `ctrl-hardened` | 90 min | da |
| 9 — Clona `tgt-defective` | 30 min | da |
| 10 — Verificare finală | 45 min | da |

Planifică Faza 7 seara: `usg fix` e dominat de I/O și merge prost cu gazda încărcată.

---

## Plan de adresare

| VM | Hostname | MAC | IP |
|---|---|---|---|
| Golden master | `<IMAGE_HOST>` | `<LAB_MAC>` | DHCP dinamic pe Default (Fazele 4–7) |
| Control | `ctrl-hardened` | `<LAB_MAC>` | rezervare în `targets` (8.0) |
| Țintă | `tgt-defective` | `<LAB_MAC>` | rezervare în `targets` (8.0) |

MAC-urile **trebuie** să fie în intervalul `00:50:56:00:00:00` – `00:50:56:3F:FF:FF`. În afara lui, VMware refuză valoarea la pornire.

Rețelele sunt descrise în `testbed-provenance.md` §5.3: Default (VLAN 1), `audit` (VLAN 20), `targets` (VLAN 30), `iot` (VLAN 40).

---

# FAZA 0 — Pregătirea gazdei

## 0.1 BIOS

Repornește, intră în BIOS (F2 pe Nitro 5):
- **Intel Virtualization Technology (VT-x)** → Enabled
- **VT-d** → Enabled

## 0.2 BitLocker, înainte de orice modificare a lanțului de boot

Dezactivarea VBS schimbă măsurătorile TPM. Fără suspendare, BitLocker cere cheia de recuperare la următorul boot.

PowerShell **ca Administrator**:

```powershell
manage-bde -protectors -get C:              # notează ID-ul și parola de recuperare, în afara laptopului
Suspend-BitLocker -MountPoint "C:" -RebootCount 3
manage-bde -status C:                       # Protection Off
```

Verifică faptul că ID-ul de recuperare coincide cu cel salvat în contul Microsoft. Dacă nu coincid, cheia din cont e de la o configurație veche.

## 0.3 Elimină stiva Hyper-V

`Win + R` → `optionalfeatures.exe` → **debifează**:
- Hyper-V (tot arborele)
- Windows Hypervisor Platform
- Virtual Machine Platform
- Windows Subsystem for Linux

```powershell
bcdedit /set hypervisorlaunchtype off
```

> ⚠️ Dacă folosești Docker Desktop sau WSL2 pentru altceva, acum le pierzi. Decide înainte de reboot.

## 0.4 VBS, Memory Integrity, Credential Guard

Settings → Privacy & security → Windows Security → Device security → Core isolation details → **Memory integrity: Off**

PowerShell ca Administrator:

```powershell
reg add "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard" /v EnableVirtualizationBasedSecurity /t REG_DWORD /d 0 /f
reg add "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard" /v RequirePlatformSecurityFeatures /t REG_DWORD /d 0 /f
reg add "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity" /v Enabled /t REG_DWORD /d 0 /f
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Lsa" /v LsaCfgFlags /t REG_DWORD /d 0 /f
```

## 0.5 Reboot, apoi verifică

```powershell
systeminfo | Select-String "Hyper-V"
```

Vrei cerințele Hyper-V listate ca disponibile, **nu** mesajul că un hypervisor a fost detectat. Confirmă pe încă două căi: Task Manager → Performance → CPU nu arată `Virtual machine`, iar Workstation nu afișează bannerul de incompatibilitate.

> `Win32_DeviceGuard` poate raporta în continuare `VirtualizationBasedSecurityStatus = 2`. WMI arată starea configurată, nu pe cea efectivă. Cele trei verificări de mai sus sunt cele care contează.

După reboot-uri:

```powershell
manage-bde -status C:                       # Protection On
```

Dacă rămâne Off: `Resume-BitLocker -MountPoint "C:"`. Rezultatul intră în `testbed-provenance.md` §3.

## 0.6 Defender

Windows Security → Virus & threat protection → Manage settings → Exclusions → Add → **Folder** → `D:\VMs\`.

## 0.7 Preferințe Workstation

Edit → Preferences → **Memory**: **„Allow some virtual machine memory to be swapped"** ← bifat (obligatoriu pe 8 GB).

---

# FAZA 1 — ISO și verificarea lui

## 1.1 Descarcă

Din `https://releases.ubuntu.com/noble/`, în `D:\VMs\iso\`:

| Fișier | Dim. |
|---|---|
| `ubuntu-24.04.5-live-server-amd64.iso` | 3,8 GB |
| `SHA256SUMS` | 891 B |
| `SHA256SUMS.gpg` | 833 B |
| `ubuntu-24.04.5-live-server-amd64.manifest` | 23 KB |

**live-server**, nu desktop.

## 1.2 Instalează Gpg4win

`https://gpg4win.org` — instalare standard. Ai nevoie doar de GnuPG.

## 1.3 Lanțul de verificare

PowerShell, în `D:\VMs\iso\`:

```powershell
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys 843938DF228D22F7B3742BC0D94AA3F0EFE21092
gpg --verify SHA256SUMS.gpg SHA256SUMS
Get-FileHash .\ubuntu-24.04.5-live-server-amd64.iso -Algorithm SHA256
Select-String -Path SHA256SUMS -Pattern "live-server"
```

La pasul 2 vrei `Good signature from "Ubuntu CD Image Automatic Signing Key..."`. Avertismentul `This key is not certified with a trusted signature` e normal. La pasul 4, linia pentru 24.04.5 trebuie să conțină exact hash-ul de la pasul 3.

> 🔐 Amprenta `843938DF...1092` o verifici independent, pe documentația Canonical și pe keyserver.

## 1.4 Arhivează proveniența

```powershell
mkdir D:\Projects\Thesis\artifacts\iso -Force
Copy-Item D:\VMs\iso\SHA256SUMS, D:\VMs\iso\SHA256SUMS.gpg, D:\VMs\iso\ubuntu-24.04.5-live-server-amd64.manifest D:\Projects\Thesis\artifacts\iso\
```

Completezi `testbed-provenance.md` §1. Cu `SHA256SUMS` și semnătura în repo, un recenzor poate reface verificarea.

---

# FAZA 2 — Rețeaua virtuală

## 2.1 Virtual Network Editor

Workstation → Edit → **Virtual Network Editor** → **Change Settings**.

- **VMnet0**, tip **Bridged**
- **„Bridged to:"** → **explicit** adaptorul fizic: `Realtek Gaming GbE Family Controller`

> ⚠️ **Nu lăsa „Automatic".** Migrează singur pe Wi-Fi sau pe un adaptor VPN și îți rupe adresarea în mijlocul unei măsurători.

## 2.2 Conectarea fizică

Cablu de la portul RJ45 al laptopului în **LS1005G**, legat la ER605W.

Pe durata construcției (Fazele 4–7), portul routerului la care e legat switch-ul stă pe **Default**, cu acces la internet: instalarea, actualizările și Ubuntu Pro au nevoie de el. Segmentarea se face o singură dată, la 8.0.

**Nu face bridge peste Wi-Fi.** Multe AP-uri nu acceptă mai multe MAC-uri pe o singură asociere.

---

# FAZA 3 — Crearea golden master-ului

## 3.1 Wizard

File → New Virtual Machine → **Custom (advanced)**

| Ecran | Valoare |
|---|---|
| Hardware compatibility | Workstation 26H1 (`virtualHW.version = 22`) — OVA-ul rezultat nu se importă în versiuni mai vechi |
| Installation | **„I will install the operating system later"** |
| Guest OS | Linux → **Ubuntu 64-bit** |
| Name | `<IMAGE_HOST>` |
| Location | `D:\VMs\<IMAGE_HOST>\` |
| Firmware | **UEFI**, **fără** Secure Boot (decizie — `testbed-provenance.md` §6) |
| Processors | 1 processor × **2 cores** |
| Memory | **2048 MB** |
| Network | **Use bridged networking** |
| I/O Controller | Paravirtualized SCSI |
| Disk type | **NVMe** |
| Disk | **Create a new virtual disk**, **40 GB**, ☐ Allocate all disk space now, ◉ **Store virtual disk as a single file** |

> ⚠️ **„I will install the OS later" nu e opțional.** Altfel pornește Easy Install, care creează un user pe care nu-l controlezi și sare peste partiționare.

## 3.2 Customize Hardware (înainte de Finish)

**Elimină:** Sound Card, Printer, USB Controller.
**Display:** debifează *Accelerate 3D graphics*.
**CD/DVD:** *Use ISO image file* → `D:\VMs\iso\ubuntu-24.04.5-live-server-amd64.iso`.
**Network Adapter:** Bridged, ☐ *Replicate physical network connection state*.

## 3.3 Opțiuni post-creare

VM → Settings → **Options**:

| Secțiune | Setare |
|---|---|
| Advanced | ☐ **„Enable side channel mitigations for Hyper-V enabled hosts"** (în 26H1 formularea e inversă față de versiunile vechi; rezultatul verificat în `.vmx` e `ulm.disableMitigations = "TRUE"`) |
| VMware Tools | ☐ Synchronize guest time with host |
| Guest Isolation | ☐ Enable drag and drop · ☐ Enable copy and paste |

## 3.4 Editează `.vmx`

VM **oprit**. În `D:\VMs\<IMAGE_HOST>\<IMAGE_HOST>.vmx`, adaugă la final:

```
ethernet0.addressType = "static"
ethernet0.address = "<LAB_MAC>"
isolation.tools.copy.disable = "TRUE"
isolation.tools.paste.disable = "TRUE"
isolation.tools.dnd.disable = "TRUE"
tools.syncTime = "FALSE"
MemTrimRate = "0"
```

Șterge liniile `ethernet0.generatedAddress*` dacă există. Închide și redeschide Workstation ca să reîncarce fișierul.

---

# FAZA 4 — Instalarea

Pornește VM-ul. La meniul GRUB: **Try or Install Ubuntu Server**.

## 4.1 Ecranele de dinainte de partiționare

| Ecran | Alegere |
|---|---|
| Language | English |
| Installer update | **Continue without updating** |
| Keyboard | ce ai fizic |
| Type of install | **Ubuntu Server** (NU „minimized") |
| | ☐ Search for third-party drivers |
| Network | DHCP — notează IP-ul și **numele interfeței** (la noi `ens32`) |
| Proxy | gol |
| Mirror | implicit sau un mirror `.ro` |

## 4.2 Partiționarea — partea critică

Alege **Custom storage layout**.

> 🔴 **Nu folosi „Use an entire disk".** CIS Level 1 Server cere puncte de montare separate, care se pot crea **doar la instalare**. Fără ele rămâi cu un reziduu permanent de reguli eșuate pe VM-ul de control.

**1. Marchează discul ca boot device:** discul (`nvme0n1`, 40G) → **Use As Boot Device**. Subiquity creează ESP de 1 GB.

**2. `/boot`:** *free space* → **Add GPT Partition** → `2G`, `ext4`, mount `/boot`.

**3. Partiția pentru LVM:** *free space* → **Add GPT Partition** → size gol (tot restul), **Leave unformatted**.

**4. Volume group:** **Create volume group (LVM)** → name `vg0`, partiția de la pasul 3, ☐ encrypted.

**5. Cele 7 logical volumes**, în ordinea din tabel:

| Name | Size | Format | Mount |
|---|---|---|---|
| `lv_root` | `12G` | ext4 | `/` |
| `lv_var` | `8G` | ext4 | `/var` |
| `lv_log` | `3G` | ext4 | `/var/log` |
| `lv_audit` | `3G` | ext4 | `/var/log/audit` |
| `lv_vartmp` | `2G` | ext4 | `/var/tmp` |
| `lv_tmp` | `2G` | ext4 | `/tmp` |
| `lv_home` | `2G` | ext4 | `/home` |

Lasă ~5G nealocați în `vg0`, pentru extinderea la cald a `/var/log/audit`.

**Verificare înainte de Done** — FILE SYSTEM SUMMARY trebuie să arate exact 9 intrări:

```
/                 12G  ext4  new logical volume
/boot            2.0G  ext4  new partition
/boot/efi        1.0G  fat32 new partition
/home            2.0G  ext4  new logical volume
/tmp             2.0G  ext4  new logical volume
/var             8.0G  ext4  new logical volume
/var/log         3.0G  ext4  new logical volume
/var/log/audit   3.0G  ext4  new logical volume
/var/tmp         2.0G  ext4  new logical volume
```

> Opțiunile de montare (`nodev`, `nosuid`, `noexec`) nu le setezi acum; le adaugă `usg fix`. Swap-ul: `/swap.img` pe root e acceptabil.

## 4.3 Profil și SSH

| Câmp | Valoare |
|---|---|
| Server's name | `<IMAGE_HOST>` |
| Username | `coszbu` |
| Password | generată exclusiv pentru testbed, fără reutilizare; păstrată în password manager |

> Numele contului apare în artefacte și în OVA. Un recenzor care reconstruiește poate folosi alt cont, cu condiția să-l înlocuiască peste tot în acest document.

**Ubuntu Pro:** **Skip for now** — se atașează în Faza 6, ca pas documentat.
**SSH Setup:** ☑ **Install OpenSSH server**. Import SSH identity: No.
**Featured snaps:** niciunul.

## 4.4 Instalarea

~15–20 minute. La final: **Reboot Now**. Dacă rămâne la „Please remove the installation medium": VM → Settings → CD/DVD → debifează *Connected*, apoi Enter.

---

# FAZA 5 — Configurația de bază

## 5.1 Primul boot

Loghează-te ca `coszbu`.

```bash
lsblk
df -h
findmnt --target /var/log/audit
ip -br link                     # numele interfeței: ens32
```

Confirmă toate cele 7 LV-uri montate. Dacă lipsește ceva, reinstalarea acum costă 40 de minute; descoperirea în Faza 7 costă o zi.

## 5.2 Actualizări și pachete de bază

```bash
sudo apt update && sudo apt -y full-upgrade
sudo apt -y install open-vm-tools chrony
sudo timedatectl set-timezone Europe/Bucharest
sudo systemctl enable --now chrony
timedatectl status
chronyc tracking
```

`System clock synchronized: yes` — obligatoriu. Instalarea `chrony` scoate `systemd-timesyncd` (pachetele sunt în conflict); e de așteptat și explică regula `package_timesyncd_installed` din auditul stock.

## 5.3 Dezactivează managementul de rețea prin cloud-init

```bash
sudo tee /etc/cloud/cloud.cfg.d/99-disable-network-config.cfg > /dev/null <<'EOF'
network: {config: disabled}
EOF
```

Altfel cloud-init suprascrie netplan la fiecare boot și modificările din Faza 8 dispar.

## 5.4 Acces cu cheie SSH

După hardening, `pam_faillock` blochează contul după câteva parole greșite. Cheia e plasa de siguranță și condiția pentru orice automatizare.

Pe laptop:

```powershell
ssh-keygen -t ed25519 -f $env:USERPROFILE\.ssh\id_ed25519_testbed -C "admin-laptop@testbed"
scp $env:USERPROFILE\.ssh\id_ed25519_testbed.pub coszbu@<IP>:~/
```

În VM:

```bash
mkdir -p ~/.ssh && chmod 700 ~/.ssh
tr -d '\r' < ~/id_ed25519_testbed.pub >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
rm ~/id_ed25519_testbed.pub
```

Pe laptop, alias-ul (`IdentitiesOnly` evită „Too many authentication failures" după hardening):

```powershell
@"
Host gm
    HostName <IP>
    User coszbu
    IdentityFile ~/.ssh/id_ed25519_testbed
    IdentitiesOnly yes
"@ | Add-Content -Encoding ascii $env:USERPROFILE\.ssh\config

ssh -o PreferredAuthentications=publickey gm echo ok       # ok, fără prompt
ssh-keygen -lf $env:USERPROFILE\.ssh\id_ed25519_testbed.pub  # amprenta → provenance §6.3
```

> **Nu modifica `sshd_config`.** Starea hardenată trebuie să rezulte exclusiv din `usg fix`.

## 5.5 Punctul de control al pachetelor

```bash
mkdir -p ~/export
dpkg-query -W -f='${Package} ${Version}\n' | sort > ~/export/pkg-manifest-gm-clean.txt
sha256sum ~/export/pkg-manifest-gm-clean.txt
wc -l < ~/export/pkg-manifest-gm-clean.txt
```

Pe laptop:

```powershell
scp gm:~/export/pkg-manifest-gm-clean.txt D:\Projects\Thesis\artifacts\
```

Hash-ul și numărul de pachete intră în `testbed-provenance.md` §11.

## 5.6 Snapshot `GM-clean`

```bash
sudo shutdown -h now
```

VM oprit → Settings → CD/DVD → **debifează Connected**.

VM → Snapshot → Take Snapshot:
- Name: `GM-clean`
- Description: `24.04.5 instalat, actualizat, partiționat CIS, cheie SSH. Fără Pro, fără USG. <n> pachete, sha256 <hash>`

---

# FAZA 6 — Instrumentație, înghețarea patch-urilor, baseline stock

> **De aici până la `GM-hardened`, starea de pachete rămâne fixă între măsurători.** Orice modificare se capturează ca punct de control, cu manifest și delta.

## 6.0 După fiecare pornire

```bash
sudo systemctl stop apt-daily.timer apt-daily-upgrade.timer
systemctl is-active apt-daily.service apt-daily-upgrade.service    # inactive ×2; dacă e activating, aștepți
```

Timerele sunt `Persistent=true`: rulările ratate cât VM-ul a stat oprit se recuperează imediat după boot, iar `unattended-upgrades` poate schimba pachete înainte să apuci să intervii. Oprirea la runtime nu modifică configurația auditată. Dacă VM-ul a stat oprit mai multe zile, pornește-l cu placa de rețea deconectată (procedura de la 7.0).

## 6.1 Ubuntu Pro și USG

Token-ul de pe `https://ubuntu.com/pro/dashboard`. Nu se scrie în documente sau în conversații.

```bash
sudo pro attach <TOKEN>
sudo pro disable livepatch
sudo pro disable esm-apps
sudo pro disable esm-infra
sudo pro enable usg
sudo apt install -y usg
sudo pro status                      # doar usg enabled
```

`livepatch` modifică kernelul în rulare, iar `esm-*` adaugă surse de pachete; ambele ar contamina baseline-ul.

```bash
dpkg-query -W -f='${Package} ${Version}\n' | sort > ~/export/pkg-manifest-gm-usg.txt
diff ~/export/pkg-manifest-gm-clean.txt ~/export/pkg-manifest-gm-usg.txt > ~/export/delta-5.4-to-6.1.txt
```

(`delta-5.4-to-6.1.txt` e numele istoric al fișierului, păstrat pentru consistența cu artefactele.)

## 6.2 Poarta de verificare

```bash
sudo usg list
sudo usg info cis_level1_server
```

**Trebuie să vezi `cis_level1_server`.** `usg info` arată benchmark-ul implementat și versiunea lui — la noi CIS Ubuntu Linux 24.04 LTS **v1.0.0** — care intră în `testbed-provenance.md` §9.1. ID-urile din manifestul de defecte se raportează la această versiune.

> 🔴 Dacă profilul NU apare, **oprește-te**. Planul cade pe 22.04 (Jammy); restul runbook-ului rămâne identic, se schimbă doar ISO-ul.

## 6.3 Lynis și restul instrumentației

```bash
sudo apt install -y lynis
command -v tmux || sudo apt install -y tmux        # necesar la 7.2; se instalează acum, nu după înghețare
dpkg-query -W -f='${Package} ${Version}\n' | sort > ~/export/pkg-manifest-gm-instrumented.txt
diff ~/export/pkg-manifest-gm-usg.txt ~/export/pkg-manifest-gm-instrumented.txt > ~/export/delta-usg-to-instrumented.txt
```

## 6.4 Înghețarea nivelului de patch

```bash
sudo apt update && date -u +%Y%m%dT%H%M%SZ | tee ~/export/patch-timestamp.txt
apt list --upgradable 2>/dev/null | tee ~/export/upgradable-pre.txt
sudo apt -o APT::Get::Always-Include-Phased-Updates=true full-upgrade -y
cat /var/run/reboot-required.pkgs 2>/dev/null        # gol = fără reboot
```

Dacă ultima comandă afișează ceva: `sudo reboot`, apoi 6.0, apoi continui.

```bash
apt list --upgradable 2>/dev/null | tee ~/export/upgradable-post.txt      # doar „Listing..."
dpkg-query -W -f='${Package} ${Version}\n' | sort > ~/export/pkg-manifest-gm-prehardening.txt
sha256sum ~/export/pkg-manifest-gm-prehardening.txt; wc -l < ~/export/pkg-manifest-gm-prehardening.txt
diff ~/export/pkg-manifest-gm-instrumented.txt ~/export/pkg-manifest-gm-prehardening.txt > ~/export/delta-instrumented-to-prehardening.txt
```

**De ce phasing forțat:** AppArmor și audit, pe care `usg fix` le instalează sau le configurează, ar fi fost altfel actualizate ca dependențe în timpul fix-ului, iar delta de hardening ar amesteca patching cu hardening. Forțarea scoate în plus setul de pachete de sub dependența de `machine-id`.

> **După înghețare, niciun `apt update` până la `GM-hardened`.** Excepție: dacă `usg fix` eșuează cu 404 (pachete retrase din arhivă), reîmprospătezi listele, notezi noul timestamp și refaci 6.4–6.7.

## 6.5 Baseline — USG

```bash
mkdir -p ~/export/stock-baseline && cd ~/export/stock-baseline && touch .start
sudo usg audit cis_level1_server > /dev/null                                  # încălzire
for i in 1 2 3; do
  sudo /usr/bin/time -v -o timing-usg-stock-$i.txt usg audit cis_level1_server > /dev/null
done
sudo find /var/lib/usg -maxdepth 1 -newer .start -name 'usg-*' -exec cp {} . \;
rm -f .start
grep -ho 'scoring:default" maximum[^>]*>[0-9.]*' usg-results-*.xml                    # același scor de 4 ori
```

## 6.6 Baseline — Lynis

```bash
cd ~/export/stock-baseline
sudo lynis audit system --quiet > /dev/null                                    # încălzire
for i in 1 2 3; do
  sudo /usr/bin/time -v -o timing-lynis-stock-$i.txt lynis audit system --quiet --report-file lynis-stock-$i.dat
done
sudo cp /var/log/lynis.log .
sudo chown -R coszbu:coszbu ~/export
grep -h '^hardening_index' lynis-stock-*.dat
```

## 6.7 Baseline — Nmap de pe Pi 5

O singură dată pe Pi 5: `sudo apt install -y nmap time` (`/usr/bin/time` lipsește din Raspberry Pi OS, iar builtin-ul bash nu suportă `-v`).

```bash
mkdir -p ~/stock-baseline && cd ~/stock-baseline
T=<IP-GM>
{ hostname; date -Is; nmap --version | head -1; ip route get $T; iw dev wlan0 get power_save 2>/dev/null; } | tee scan-conditions.txt
sudo nmap -sV -O -p- -T4 $T > /dev/null                                        # încălzire
for i in 1 2 3; do
  sudo /usr/bin/time -v -o timing-nmap-stock-$i.txt nmap -sV -O -p- -T4 -oA stock-nmap-$i $T
done
sudo chown coszbu:coszbu ~/stock-baseline/*
grep -E 'MAC Address|open|OS details' stock-nmap-1.nmap
```

Linia `MAC Address` trebuie să arate `<LAB_MAC> (VMware)`. Altfel ai scanat altă mașină: adresa GM-ului e dinamică până la 8.0.

## 6.8 Artefactele pe laptop

În VM:

```bash
sudo cp /var/log/apt/history.log ~/export/apt-history-prehardening.log
sudo chown -R coszbu:coszbu ~/export
ls -la ~/export ~/export/stock-baseline
```

Pe laptop:

```powershell
cd D:\Projects\Thesis\artifacts
scp -r gm:~/export/* .
scp -r coszbu@<IP-Pi5>:~/stock-baseline/* .\stock-baseline\
cd D:\Projects\Thesis
git add -A
git commit -m "Faza 6: instrumentatie, inghetare patch-uri, baseline stock"
```

## 6.9 Snapshot `PRE-HARDENING`

```bash
systemctl --failed          # 0 loaded units listed
sudo poweroff
```

Snapshot `PRE-HARDENING`:

```
<n> pachete, <hash scurt> — actualizat la <patch-timestamp> (phasing forțat), kernel <versiune>.
USG + Lynis instalate; baseline stock capturat. Acces cu cheie ed25519. Punct de revenire pentru Faza 7.
```

Apoi VM → Settings → Network Adapter → ☐ **Connect at power on**, pentru pornirile din Faza 7.

---

# FAZA 7 — Hardening

## 7.0 Pornirea controlată — la fiecare pornire din Faza 7

1. Placa de rețea e setată să nu se conecteze la pornire (6.9).
2. Pornești VM-ul și, în consola VMware (fără rețea nu ai SSH):
   ```bash
   sudo systemctl stop apt-daily.timer apt-daily-upgrade.timer
   dpkg-query -W -f='${Package} ${Version}\n' | sort | sha256sum      # hash-ul ultimului punct de control
   ```
3. VM → Removable Devices → Network Adapter → **Connect**. De pe laptop: `ssh gm`. Dacă nu răspunde, afli adresa în consolă cu `ip -br addr` și actualizezi alias-ul.

> Înainte de orice `reboot` din guest în Faza 7, deconectezi placa din același meniu, apoi reiei de la pasul 2. Un reboot din guest nu resetează starea plăcii.

## 7.1 Planul de remediere și deciziile

```bash
mkdir -p ~/export/hardened-baseline
sudo usg generate-fix cis_level1_server --output /home/coszbu/export/hardened-baseline/usg-fix-plan.sh
sudo chown coszbu:coszbu ~/export/hardened-baseline/usg-fix-plan.sh
grep -c 'BEGIN fix' ~/export/hardened-baseline/usg-fix-plan.sh
grep 'BEGIN fix' ~/export/hardened-baseline/usg-fix-plan.sh | grep -oE 'rule_[a-z0-9_-]+' | grep -E 'ufw|nftables|iptables|chrony|timesync|sshd_limit_user_access|grub2|faillock'
```

Dacă `--output` nu e acceptat, `sudo usg generate-fix --help` arată forma corectă. Comanda doar scrie un script, nu modifică sistemul.

Citești planul pentru regulile cu risc și decizi **înainte** de fix:

| Reguli | Riscul | Ce verifici în plan |
|---|---|---|
| `check_ufw_active`, `set_ufw_default_rule`, `ufw_rules_for_open_ports` | ufw activ cu politică implicită „deny", fără regulă pentru 22/tcp: acces SSH pierdut | dacă se adaugă o regulă pentru 22/tcp |
| perechile chrony / timesyncd și ufw / nftables | fix-ul alege câte o jumătate din fiecare pereche | ce jumătate; dacă dezactivează `chrony` sau scoate `ufw` |
| `sshd_limit_user_access` | `AllowUsers` / `AllowGroups` fără contul tău: SSH refuzat | ce valoare setează |
| `grub2_uefi_password` | parolă GRUB cerută la boot | dacă o setează automat |
| `pam_faillock` | blocarea contului după parole greșite | pragul și durata |

Dacă o regulă trebuie modificată sau exclusă, folosești tailoring, mecanismul oficial:

```bash
sudo usg generate-tailoring cis_level1_server /home/coszbu/export/hardened-baseline/tailoring.xml
# după editare, toate comenzile USG din Faza 7 și de pe clone folosesc fișierul în locul profilului:
sudo usg fix --tailoring-file /home/coszbu/export/hardened-baseline/tailoring.xml
sudo usg audit --tailoring-file /home/coszbu/export/hardened-baseline/tailoring.xml
```

Tailoring-ul schimbă ce înseamnă „hardenat CIS L1" în lucrare. Decizia și motivarea intră în `testbed-provenance.md` §10.

## 7.2 Remedierea

```bash
tmux new -s harden
sudo /usr/bin/time -v -o /home/coszbu/export/hardened-baseline/timing-usg-fix.txt usg fix cis_level1_server 2>&1 | tee /home/coszbu/export/hardened-baseline/usg-fix.log
```

`Ctrl+B` apoi `D` ca să te detașezi; `tmux attach -t harden` ca să revii.

> ⏱️ **90–150 de minute**, majoritatea pentru `aide --init`. Nu încărca gazda: fără browser, fără alt VM.

## 7.3 Reboot și verificări funcționale

Deconectezi placa de rețea, `sudo reboot`, apoi pașii 2–3 din 7.0.

```bash
systemctl --failed
ss -tlnp
sudo journalctl -p err -b --no-pager | tail -30
```

De pe laptop: `ssh gm echo ok`. Dacă e refuzat, din consola VMware:

```bash
sudo faillock --user coszbu --reset
sudo sshd -T | grep -iE 'allowusers|allowgroups|pubkeyauthentication'
sudo ufw status verbose
```

Punctul de control al pachetelor:

```bash
dpkg-query -W -f='${Package} ${Version}\n' | sort > ~/export/pkg-manifest-gm-hardened.txt
sha256sum ~/export/pkg-manifest-gm-hardened.txt; wc -l < ~/export/pkg-manifest-gm-hardened.txt
diff ~/export/pkg-manifest-gm-prehardening.txt ~/export/pkg-manifest-gm-hardened.txt > ~/export/delta-prehardening-to-hardened.txt
```

## 7.4 Baseline post-hardening și reziduul

Repeți 6.5–6.7 cu `hardened` în loc de `stock` în numele fișierelor, în `~/export/hardened-baseline` (VM) și `~/hardened-baseline` (Pi 5). Nmap-ul se rulează din aceeași poziție și pe aceeași interfață ca baseline-ul stock, ca diferența să fie efectul hardening-ului, nu al căii.

Reziduul, din cel mai recent raport:

```bash
cd ~/export/hardened-baseline
python3 - <<'EOF'
import glob, xml.etree.ElementTree as ET
f = sorted(glob.glob('usg-results-*.xml'))[-1]
for ev, el in ET.iterparse(f):
    if el.tag.endswith('rule-result'):
        if el.find('{*}result').text == 'fail':
            print(el.get('severity'), el.get('idref').replace('xccdf_org.ssgproject.content_rule_', ''))
        el.clear()
EOF
```

Fiecare regulă rămasă eșuată intră în `testbed-provenance.md` §10, cu motivul. E **podeaua de fals-pozitive**: baza față de care judeci orice raportare a SLM-ului pe VM-ul de control. Reziduul conține prin construcție câte o regulă din fiecare pereche de reguli alternative.

## 7.5 Detașarea Pro și testul fără rețea

```bash
sudo pro detach
dpkg-query -W -f='${Package} ${Version}\n' | sort | sha256sum      # tot hash-ul de la 7.3
```

Deconectezi placa de rețea. Rețeaua `targets` nu are acces la internet, deci clonele nu pot reatașa Pro. Verifici acum că auditul merge fără Pro și fără rețea:

```bash
sudo usg audit cis_level1_server > /dev/null && echo USG-OFFLINE-OK
```

Dacă eșuează, testezi alternativa, `oscap` direct pe același conținut:

```bash
ls /usr/share/usg-benchmarks/ubuntu2404_CIS_1/
sudo oscap xccdf eval --profile xccdf_org.ssgproject.content_profile_cis_level1_server \
  --results /tmp/oscap-offline.xml /usr/share/usg-benchmarks/ubuntu2404_CIS_1/ssg-ubuntu2404-xccdf.xml > /dev/null
grep -o 'scoring:default" maximum[^>]*>[0-9.]*' /tmp/oscap-offline.xml
```

Dacă scorul e identic cu cel de la 7.4, `oscap` înlocuiește `usg audit` pe clone; decizia intră în provenance. Dacă nici asta nu merge, **te oprești**: clonele nu pot fi auditate, iar problema se rezolvă înainte de clonare.

Reconectezi placa.

## 7.6 Curățenia dinaintea `GM-hardened`

Rapoartele de audit rămase pe GM ar ajunge în ambele clone și ar putea intra în evidence bundle-ul SLM-ului: ieșirea unui braț ar deveni intrare pentru altul.

Întâi, **tot ce e în `~/export` ajunge pe laptop** (6.8, cu `hardened-baseline`), plus fișierele Nmap de pe Pi 5, și faci commit. Apoi, în VM:

```bash
ls -la ~/export                           # verifici că totul e deja pe laptop
rm -rf ~/export ~/pkg-manifest-*.txt
sudo rm -f /root/pkg-manifest-gm.txt
sudo rm -f /var/lib/usg/usg-results-* /var/lib/usg/usg-report-*
sudo rm -f /var/log/lynis.log /var/log/lynis-report.dat
sudo grep -rli '<email-cont-Pro>' /var/lib/ubuntu-advantage /var/log 2>/dev/null    # trebuie să nu afișeze nimic
sudo apt clean
```

Dacă `grep` afișează fișiere, le golești cu `sudo truncate -s 0 <fișier>` și notezi în provenance.

```bash
history -c; rm -f ~/.bash_history; sudo rm -f /root/.bash_history; unset HISTFILE
sudo poweroff
```

Logurile de sistem (journal, `auth.log`) rămân: sunt identice pe ambele clone și fac parte din starea hardenată. Dacă evidence bundle-urile includ loguri, filtrarea se face la colectare.

## 7.7 Snapshot `GM-hardened` și OVA

VM → Settings → Network Adapter → ☑ **Connect at power on**. Fără ea, clonele pornesc fără rețea.

Snapshot `GM-hardened`:

```
CIS L1 Server (CIS v1.0.0) aplicat prin usg [+ tailoring: <fișier>]. Scor <x>, reziduu <n> reguli.
Pro detașat, audit offline validat, curățat. <n> pachete, sha256 <hash scurt>.
```

Export OVF (meniul File) → `D:\VMs\export\<IMAGE_HOST>.ova`, în afara repo-ului.

```powershell
Get-FileHash D:\VMs\export\<IMAGE_HOST>.ova -Algorithm SHA256
```

Hash-ul intră în `testbed-provenance.md` §11.

---

# FAZA 8 — Segmentarea rețelei și clona `ctrl-hardened`

## 8.0 Segmentarea — o singură dată, înainte de prima clonă

**Înainte de mutare**, cât Pi 5 are încă internet pe Default: tot ce îi trebuie (llama.cpp, modelele GGUF cu sha256, pachetele). Rețeaua `audit` nu are acces la internet. Faci și un backup al configurației din controller, în afara repo-ului public: conține parolele Wi-Fi.

1. **Porturile routerului.** Portul la care e legat switch-ul trece pe **VLAN 30** (`targets`). Pi 5 primește un port separat, pe **VLAN 20** (`audit`), cu Pi 4 între ele dacă îl folosești ca bridge de captură. Switch-ul e nemanaged: toate dispozitivele de pe el ajung în rețeaua portului de uplink.
2. **Gazda fără IP în `targets`.** Ethernet-ul Nitro 5 rămâne doar pentru VM-uri; administrarea trece pe Wi-Fi (Default).
   ```powershell
   Get-NetAdapter                                                   # numele adaptorului Realtek
   Disable-NetAdapterBinding -Name "<nume>" -ComponentID ms_tcpip, ms_tcpip6
   Get-NetAdapterBinding -Name "<nume>"                             # VMware Bridge Protocol rămâne activ
   ```
3. **Pi 5 pe cablu, în `audit`.**
   ```bash
   ip -br addr show eth0                 # adresă în 192.168.20.0/24
   sudo nmcli radio wifi off             # abia după ce accesul prin cablu funcționează
   ```
4. **SSID-ul pentru `iot`**, legat de VLAN 40, pe 2,4 GHz (toate MCU-urile sunt doar 2,4 GHz).
5. **ACL-urile:**

   | De la | Către | Regulă |
   |---|---|---|
   | `audit` | `targets`, `iot` | permis, toate porturile |
   | `targets`, `iot` | `audit` | blocat pentru conexiuni noi; răspunsurile trec |
   | `targets` | Pi 4, UDP 123 | permis (NTP), dacă Pi 4 e serverul de timp |
   | `targets` | `iot` (și invers) | blocat |
   | Default | rețelele de laborator | permis (administrare) |
   | `audit`, `targets`, `iot` | Default, internet | blocat |

6. **Protecțiile anti-flood / anti-scan** ale routerului nu se aplică traficului `audit → targets`. Un `-p- -T4` trimite zeci de mii de SYN-uri în câteva secunde.
7. **Rezervările DHCP:** `<LAB_MAC>` și `…:02` în `targets`; `eth0` al lui Pi 5 în `audit`.
8. **Backup-ul controllerului** după modificări, lângă cel de dinainte.

Totul se consemnează în `testbed-provenance.md` §5.3, iar decizia de plasare a auditorului în registrul de decizii.

> **Varianta aplicată din 2026-11-19 (Fazele 8–9).** Până la adaptorul USB-Ethernet din portul 4 (proveniență §5.1), clonele stau pe rețeaua host-only **VMnet1**: fără internet, accesibile doar de pe gazdă, prin SSH (în consola VMware paste-ul e dezactivat). La Faza 10, placa trece pe rețeaua bridged a adaptorului (VMnet2), iar rezervările din `targets` se aplică. Pentru clone, gazda folosește un fișier separat de chei de host: `ssh -o UserKnownHostsFile=%USERPROFILE%\.ssh\known_hosts_lab coszbu@<adresa>`.

## 8.1 Clonează

VM oprit, pe snapshot-ul `GM-hardened`. VM → Manage → **Clone**:
- Clone from: **An existing snapshot** → `GM-hardened`
- Clone method: ◉ **Create a full clone** (NU linked)
- Name: `ctrl-hardened`
- Location: `D:\VMs\ctrl-hardened\`

## 8.2 MAC-ul și rețeaua

Cel mai simplu, din setările VM-ului → Network Adapter: **Host-only** (până la Faza 10), ☑ **Connect at power on** (în `GM-hardened` e debifat), **Advanced → MAC Address** `<LAB_MAC>`. Echivalent, cu VM-ul oprit, în `D:\VMs\ctrl-hardened\ctrl-hardened.vmx`:

```
ethernet0.addressType = "static"
ethernet0.address = "<LAB_MAC>"
```

Șterge eventualele linii `ethernet0.generatedAddress*`.

## 8.3 Rezervarea

Verifici în controller că rezervarea pentru `<LAB_MAC>` din 8.0 există.

## 8.4 Resetarea identității

Pornește VM-ul. În consolă, `ip -br addr` dă adresa; apoi intri prin SSH, ca să poți lipi comenzile. Întâi verificările (se opresc aici dacă nu ies):

```bash
ping -c1 -W2 1.1.1.1 ; echo "ping: $?"        # trebuie să eșueze: clona nu are internet
sudo systemctl stop apt-daily.timer apt-daily-upgrade.timer
dpkg-query -W -f='${Package} ${Version}\n' | sort | sha256sum   # 26f392559659… (GM-hardened)
```

Apoi tot blocul, în ordine. Hostname-ul e neutru: `<TARGET_HOST>` aici, `<TARGET_HOST>` la 9.4 (proveniență §5.2).

```bash
# machine-id
sudo truncate -s 0 /etc/machine-id
sudo rm -f /var/lib/dbus/machine-id
sudo systemd-machine-id-setup
sudo ln -sf /etc/machine-id /var/lib/dbus/machine-id

# chei SSH host
sudo rm -f /etc/ssh/ssh_host_*
sudo dpkg-reconfigure openssh-server

# hostname (neutru: numele de rol nu trebuie să ajungă în ce citește auditorul)
sudo hostnamectl set-hostname <TARGET_HOST>
sudo sed -i 's/<IMAGE_HOST>/<TARGET_HOST>/g' /etc/hosts

# identificator DHCP pe MAC, nu pe DUID
sudo tee /etc/netplan/99-lab.yaml > /dev/null <<'EOF'
network:
  version: 2
  ethernets:
    ens32:
      dhcp4: true
      dhcp-identifier: mac
EOF
sudo chmod 600 /etc/netplan/99-lab.yaml
# fără `netplan apply` când rulezi prin SSH: poate schimba adresa și taie sesiunea;
# configurația se aplică la reboot-ul de mai jos

# cloud-init: șterge starea instanței
sudo cloud-init clean --logs

sudo reboot
```

> Interfața e `ens32` (verificat cu `ip -br link` la 5.1). Cu alt nume în netplan, clona rămâne fără rețea după reboot.

> Cheile de host sunt regenerate înainte de schimbarea hostname-ului, deci comentariul din fișierele `.pub` rămâne `root@<IMAGE_HOST>`. E doar o etichetă; ordinea se păstrează la ambele clone, ca perechea să fie construită la fel.

> **De ce `dhcp-identifier: mac`:** fără el, ambele clone trimit același DUID, clonat din master, și primesc același lease.

## 8.5 Verificare

```bash
hostnamectl                    # hostname corect, Machine ID nou
ip -br addr                    # IP-ul rezervat
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
systemctl --failed             # gol
```

Adresa se poate schimba după reboot (DHCP identificat acum după MAC). Pe laptop, cheia veche a adresei se scoate din `known_hosts_lab`, iar cheia nouă se acceptă doar dacă amprenta e cea afișată de `ssh-keygen -lf` în consolă.

## 8.6 Hardening-ul a supraviețuit clonării

Cu varianta validată la 7.5 (fără `pro attach`: `targets` nu are internet):

```bash
mkdir -p ~/export
sudo usg audit cis_level1_server > /dev/null
sudo sh -c 'cp "$(ls -t /var/lib/usg/usg-results-*.xml | head -1)" /home/coszbu/export/'
sudo rm -f /var/lib/usg/usg-results-* /var/lib/usg/usg-report-*
```

Rezultatul trebuie să fie **identic regulă cu regulă** cu cel de la 7.4. Raportul se scoate din `/var/lib/usg` din același motiv ca la 7.6.

## 8.7 Amprenta `/etc`

```bash
sudo find /etc -type f -exec sha256sum {} \; 2>/dev/null | sort -k2 > ~/export/etc-hashes-ctrl.txt
sudo chown -R coszbu:coszbu ~/export
wc -l < ~/export/etc-hashes-ctrl.txt
```

```
mkdir D:\Projects\Thesis\artifacts\clone-ctrl-<data>
scp -o UserKnownHostsFile=%USERPROFILE%\.ssh\known_hosts_lab coszbu@<adresa>:~/export/* D:\Projects\Thesis\artifacts\clone-ctrl-<data>\
```

Apoi, pe clonă, `rm -rf ~/export`, ca ambele clone să ajungă în aceeași stare.

## 8.8 Snapshot

```bash
sudo shutdown -h now
```

Snapshot: `CTRL-BASELINE` — `Clonă din GM-hardened. Identitate resetată (<TARGET_HOST>). Audit identic cu master. ZERO defecte injectate.`

---

# FAZA 9 — Clona 2: `tgt-defective`

Identic cu 8.1–8.8, cu valorile de mai jos.

## 9.1–9.3 Clonare, MAC, rezervare

- Clone from snapshot: **`GM-hardened`** (nu din `ctrl-hardened`!)
- Name: `tgt-defective`
- MAC: `<LAB_MAC>`, host-only, `Connect at power on` bifat (8.2)
- Rezervarea pentru `…:02` din 8.0 (se aplică la Faza 10)

## 9.4 Resetarea identității

Blocul de la 8.4, cu:

```bash
sudo hostnamectl set-hostname <TARGET_HOST>
sudo sed -i 's/<IMAGE_HOST>/<TARGET_HOST>/g' /etc/hosts
```

Apoi 8.5 și 8.6, cu alias-ul `tgt`.

## 9.5 Amprenta `/etc`

```bash
sudo find /etc -type f -exec sha256sum {} \; 2>/dev/null | sort -k2 > ~/export/etc-hashes-tgt.txt
sudo chown -R coszbu:coszbu ~/export
```

```
mkdir D:\Projects\Thesis\artifacts\clone-tgt-<data>
scp -o UserKnownHostsFile=%USERPROFILE%\.ssh\known_hosts_lab coszbu@<adresa>:~/export/* D:\Projects\Thesis\artifacts\clone-tgt-<data>\
```

Apoi `rm -rf ~/export` pe clonă.

## 9.6 Dovada că perechea e identică

```bash
diff etc-hashes-ctrl.txt etc-hashes-tgt.txt
```

**Diferențele acceptabile sunt exact acestea:**
- `/etc/machine-id`
- `/etc/hostname`
- `/etc/hosts`
- `/etc/ssh/ssh_host_*`

`/etc/netplan/99-lab.yaml` are același hash pe ambele. **Orice altă diferență e un bug în procedură.** Ieșirea `diff` intră în `testbed-provenance.md` §11.

## 9.7 Snapshot

Snapshot: `TGT-PREINJECT` — `Clonă din GM-hardened. Identitate resetată (<TARGET_HOST>). Diff față de ctrl: doar identitate. Pregătit pentru injecție.`

Configurațiile se aplică din acest snapshot, cu Ansible (`ansible/README-ansible.md`): fiecare pornește cu o revenire la `TGT-PREINJECT`, iar prima e configurația de control A-C001. Din Faza 10, revenirea se face la copilul lui, `TGT-PREINJECT-V30`, care diferă doar prin placa de rețea (10.0).

---

# FAZA 10 — Verificarea finală

Ambele clone pornite; Pi 5 în `audit`, pe cablu.

## 10.0 Adaptorul USB-Ethernet și VMnet2 (adăugat 2026-12-08)

Clonele trec din host-only (VMnet1) în `targets`, printr-un al doilea adaptor legat direct în portul 4 al routerului (VLAN nativ 30, proveniență §5.1).

1. **Adaptorul:** HP USB-C, Realtek USB GbE Family Controller (`USB\VID_0BDA&PID_8153`), cablu direct în portul 4. În Windows apare ca `Ethernet 2`.
2. **Gazda fără adresă în `targets`** (PowerShell ca administrator). Rămân active doar VMware Bridge și filtrele de captură:
   ```powershell
   $n = "Ethernet 2"
   Disable-NetAdapterBinding -Name $n -ComponentID ms_tcpip, ms_tcpip6, ms_lltdio, ms_rspndr, ms_lldp
   Disable-NetAdapterPowerManagement -Name $n
   Get-NetAdapterBinding -Name $n | ft DisplayName, ComponentID, Enabled      # vmware_bridge: True
   Set-NetIPInterface -InterfaceAlias $n -AddressFamily IPv4 -Dhcp Disabled
   Get-NetIPAddress -InterfaceAlias $n -ErrorAction SilentlyContinue          # nicio adresă IPv4
   Find-NetRoute -RemoteIPAddress <TARGET_IP> | Select -First 1 InterfaceAlias, NextHop   # Ethernet, <ROUTER_IP>
   ```
   Pe 2026-12-09, adresa primită prin DHCP a rămas pe adaptor după dezactivarea legăturilor și după `Restart-NetAdapter`; a dispărut abia cu DHCP-ul oprit pe interfață. Verificarea de după prima repornire: pe adaptor nu mai rămâne nicio adresă, nici `fe80`.
3. **Virtual Network Editor** (Change Settings): VMnet0 Bridged, legată explicit de `Realtek Gaming GbE Family Controller`; VMnet2 Bridged, legată explicit de `Realtek USB GbE Family Controller`. Niciuna pe „Automatic”: cu „Auto-bridging”, VMnet0 ocupă toate plăcile și nicio altă rețea nu mai poate fi legată (`There are no un-bridged host network adapters`).
4. **Placa clonelor:** pe `tgt-defective` și `ctrl-hardened`, aceeași placă (MAC-ul static nu se schimbă), pe Custom: VMnet2, cu „Connect at power on” bifat. Fără o a doua placă: ar avea alt MAC, deci altă adresă, și o interfață în plus în ghid.
5. **Snapshot-ul de lucru `TGT-PREINJECT-V30`.** Un snapshot VMware păstrează și setările mașinii: revenirea la `TGT-PREINJECT` readuce placa pe VMnet1 (verificat 2026-12-08). Cu `tgt-defective` oprit și placa pe VMnet2:
   ```powershell
   $vmx = "D:\VMs\tgt-defective\tgt-defective.vmx"
   $vmrun = "C:\Program Files\VMware\VMware Workstation\vmrun.exe"
   & $vmrun -T ws snapshot $vmx TGT-PREINJECT-V30
   & $vmrun -T ws revertToSnapshot $vmx TGT-PREINJECT-V30
   Select-String $vmx -Pattern '^ethernet0\.(connectionType|vnet)'        # "custom", "VMnet2"
   ```
   Snapshot copil, făcut cu mașina oprită (fără `.vmem`): discul e același ca în `TGT-PREINJECT`; diferă doar placa. `LAB_REVERT_CMD` trimite de aici înainte la `TGT-PREINJECT-V30` (`ansible/README-ansible.md`). `ctrl-hardened` nu revine automat, deci nu are nevoie de snapshot nou.
6. **Adresa și cheia SSH a țintei**, la prima pornire în `targets`: în `inventory.ini` (doar pe laptop), `ansible_host=<TARGET_IP>`. Cheia de host e aceeași ca pe VMnet1; se verifică amprenta înainte de a o adăuga, din WSL:
   ```bash
   ssh-keygen -l -F <HOSTONLY_IP> -f ~/.ssh/known_hosts                  # amprenta cunoscută
   ssh-keyscan -t ed25519 <TARGET_IP> 2>/dev/null | ssh-keygen -lf -   # trebuie să fie aceeași
   ssh-keyscan -t ed25519 <TARGET_IP> 2>/dev/null >> ~/.ssh/known_hosts   # doar dacă e aceeași
   ```
   Amprentele de referință: `<TARGET_HOST>` `SHA256:9jPioHgX…` (8.5), `<TARGET_HOST>` `SHA256:m5LZiDwU…` (verificată în consolă pe 2026-12-09); `N2ZAsHn8…` e cheia GM-ului, nu a clonelor.
7. **Rutele din WSL.** Rețeaua internă a WSL poate acoperi `audit` și `targets` (pe 2026-12-09: `192.168.16.0/20`); atunci WSL le caută direct pe `eth0` (`Destination Host Unreachable`). Scriptul `/usr/local/sbin/lab-routes.sh` pune `192.168.20.0/24` și `192.168.30.0/24` prin gateway-ul WSL și rulează la fiecare pornire (`/etc/wsl.conf`, `[boot]`, `command = /usr/local/sbin/lab-routes.sh`). Verificare după `wsl --shutdown`: `ip route` arată ambele rute, iar `ansible lab_target -m ansible.builtin.ping` dă `pong`.

8. **Rutele din Windows (adăugat 2026-12-14; verificarea cerută de coordonatoare pe 2026-12-15).** Ruta on-link a plăcii WSL din Windows (`vEthernet (WSL (Hyper-V firewall))`, pe 2026-12-14 `192.168.16.1/20`) poate acoperi `audit` și `targets`. Intervalul WSL se poate schimba la repornire. Fără o rută mai specifică, Windows trimite traficul spre clone în placa WSL, iar Ansible dă `UNREACHABLE` (timeout SSH). Rutele prin router, persistente, puse o dată (PowerShell ca administrator):
   ```powershell
   New-NetRoute -DestinationPrefix 192.168.30.0/24 -InterfaceAlias Ethernet -NextHop <ROUTER_IP>
   New-NetRoute -DestinationPrefix 192.168.20.0/24 -InterfaceAlias Ethernet -NextHop <ROUTER_IP>
   ```
   **Verificarea dinaintea fiecărui lot, obligatorie** (și după orice repornire a gazdei sau `wsl --shutdown`); lotul nu pornește dacă un punct nu trece:
   ```powershell
   Get-NetIPAddress -InterfaceAlias "vEthernet (WSL (Hyper-V firewall))" -AddressFamily IPv4 | ft IPAddress, PrefixLength   # intervalul WSL de azi, de notat
   Get-NetRoute -DestinationPrefix 192.168.30.0/24, 192.168.20.0/24 | ft DestinationPrefix, InterfaceAlias, NextHop, Store   # Ethernet, <ROUTER_IP>, Active și Persistent
   Find-NetRoute -RemoteIPAddress <TARGET_IP> | Select -Last 1 InterfaceAlias, NextHop                                   # Ethernet, <ROUTER_IP>
   Test-NetConnection <TARGET_IP> -Port 22 -InformationLevel Quiet                                                       # True
   ```
   ```bash
   ip route | grep -E '192\.168\.(20|30)\.'     # ambele rute, prin gateway-ul WSL de azi
   ansible lab_target -m ansible.builtin.ping      # pong
   ```
   Dacă intervalul WSL s-a schimbat, rutele din Windows rămân corecte (sunt mai specifice), dar `lab-routes.sh` trebuie să fi pus rutele din WSL prin noul gateway: `ip route` le arată. Rutele se scot cu `Remove-NetRoute -DestinationPrefix <prefix>`.

## 10.1 ACL-urile, din ambele sensuri

De pe Pi 5:

```bash
nmap -Pn -p 22 <IP-ctrl>                                                    # 22/tcp open
```

De pe o clonă, cu `/dev/tcp`, ca să nu instalezi nimic pe ținta auditată:

```bash
timeout 3 bash -c '</dev/tcp/<IP-Pi5>/22' && echo DESCHIS || echo BLOCAT     # BLOCAT
timeout 3 bash -c '</dev/tcp/1.1.1.1/443' && echo DESCHIS || echo BLOCAT     # BLOCAT
```

Dacă Pi 5 vede totul `filtered`, regula `targets → audit` blochează și răspunsurile, nu doar conexiunile noi. Ieșirile se arhivează: sunt dovada pentru izolare și pentru „complet on-device".

## 10.2 Protecțiile routerului

Confirmi în controller că protecțiile anti-flood / anti-scan nu se aplică traficului `audit → targets` și notezi setarea.

## 10.3 Calibrarea de transparență

Aceeași scanare pe `ctrl-hardened`, din două poziții:

```bash
sudo nmap -e eth0 -sV -O -p- -T4 -oA calib-routed-ctrl <IP-ctrl>
# Pi 5 mutat temporar în targets (cablul în switch), apoi:
sudo nmap -e eth0 -sV -O -p- -T4 -oA calib-l2-ctrl <IP-ctrl>
diff <(grep -E '^[0-9]+/|^Not shown' calib-routed-ctrl.nmap) <(grep -E '^[0-9]+/|^Not shown' calib-l2-ctrl.nmap)
```

Stările porturilor și serviciile trebuie să coincidă. Hop-urile, MAC-ul și timpul vor diferi, și e de așteptat. Dacă stările diferă, routerul modifică măsurătoarea și problema se rezolvă înaintea injecției.

### 10.3b Pi 5 în `targets`, prin portul 5 (aprobată de coordonatoare și rulată pe 2026-12-09)

Din 2026-11-17, switch-ul e în portul 2 (Default), deci „cablul în switch” de mai sus nu mai duce în `targets`, iar portul 4 e ocupat de adaptorul clonelor. Pi 5 ajunge în `targets` prin portul 5 (`iot`, liber), trecut temporar pe VLAN 30. Aceeași mutare servește și pentru partea de pe Pi din 10.5. Condițiile coordonatoarei: adresă statică pe Pi, `192.168.30.200`, fără DHCP (nu `.1`, `.10`, `.20`, `.101`, `.102`); ce e în portul 5 și distanța așteptată se notează dinainte; un backup al controllerului înainte și unul după, cu diferența consemnată; la final, o scanare prin router care confirmă starea de dinainte; totul înaintea rulării A-C001 din 10.6. Desfășurarea și ieșirile: `artifacts/faza10-20261209/10.3b-plan.txt` și `pi/`.

0. **Pe Pi, cât e în `audit`:** profilul activ (`nmcli -t -f NAME,DEVICE con show --active`), lipsa altor clienți DHCP (`systemctl is-active systemd-networkd dhcpcd; pgrep -a 'dhclient|dhcpcd'`) și valoarea `sysctl net.ipv6.conf.eth0.disable_ipv6`, pentru pasul 6.
1. **Dinainte:** starea portului 5 (Devices → ER605W → Manage Device → Ports, plus verificare fizică), niciun client cu `.200` (Clients → All) și distanța așteptată: 2 hopuri prin router (10.3), 1 hop direct.
2. **Backup 1:** Global → Settings → Maintenance → Backup (opțiunile implicite) → Export to Local File; copiat în `private/`, sha256 verificat pe copie, apoi originalul șters din Downloads.
3. **Portul 5 pe VLAN 30, în două modificări.** Native VLAN oferă doar rețelele asociate portului, iar `targets` e asociată doar portului 4:
   1. Network Config → LAN → `targets` → Edit → Next → Select Device Port: LAN5 bifat lângă LAN4 → Next → Apply;
   2. Devices → ER605W → Manage Device → Ports → LAN5 → Native VLAN `targets(30)` → Apply.
4. **Pi 5 pe adresă statică, fără DHCP.** Prin SSH, cât Pi e încă în `audit`. NetworkManager nu mai administrează `eth0` (deci nu cere adresă când se schimbă cablul), adresa se pune abia după ce cablul a fost scos și băgat la loc; nimic nu se scrie în configurația salvată:
   ```bash
   sudo -v
   sudo setsid nohup sh -c '
     nmcli device set eth0 managed no; ip link set eth0 up
     sysctl -qw net.ipv6.conf.eth0.disable_ipv6=1
     ip addr flush dev eth0
     until [ "$(cat /sys/class/net/eth0/carrier 2>/dev/null)" = 0 ]; do sleep 1; done
     until [ "$(cat /sys/class/net/eth0/carrier 2>/dev/null)" = 1 ]; do sleep 1; done
     sleep 2
     ip addr add 192.168.30.200/24 dev eth0
     ip route replace default via 192.168.30.1 dev eth0
   ' > /tmp/to-vlan30.log 2>&1 < /dev/null &
   ```
   Sesiunea SSH cade. Cablul lui Pi 5 trece din portul 3 în portul 5. De pe laptop: `ssh -o HostKeyAlias=<AUDIT_IP> coszbu@192.168.30.200`.
5. **Scanările directe și 10.5 de pe Pi.** Întâi `cd ~/faza10`: sesiunea nouă începe în `~`, iar comparația caută acolo scanarea rutată.
   ```bash
   cd ~/faza10
   ip -br addr show eth0; ip route                       # doar 192.168.30.200/24, default via 192.168.30.1
   for i in 1 2 3; do sudo nmap -e eth0 -sV -O -p- -T4 -oA calib-l2-ctrl-$i <TARGET_IP> >/dev/null
     echo "$i: $(grep -E '^Network Distance|^OS details' calib-l2-ctrl-$i.nmap | tr '\n' ' ')"; done
   diff <(grep -E '^[0-9]+/|^Not shown' calib-routed-ctrl.nmap) <(grep -E '^[0-9]+/|^Not shown' calib-l2-ctrl-1.nmap) && echo "PORTURI SI SERVICII IDENTICE"
   for ip in 192.168.30.10 192.168.30.20; do ping -c 2 -W 1 $ip
     timeout 6 bash -c "</dev/tcp/$ip/80" && echo "$ip DESCHIS" || echo "$ip BLOCAT"; ip neigh show $ip; done 2>&1 | tee 10.5-pi.txt
   ```
6. **Pi 5 înapoi în `audit`.** Prin SSH pe `192.168.30.200`, cu valoarea `disable_ipv6` de la pasul 0 în loc de `<V>`; NetworkManager preia din nou `eth0` abia după ce cablul a fost mutat:
   ```bash
   sudo -v
   sudo setsid nohup sh -c '
     ip addr flush dev eth0; ip route flush dev eth0
     until [ "$(cat /sys/class/net/eth0/carrier 2>/dev/null)" = 0 ]; do sleep 1; done
     until [ "$(cat /sys/class/net/eth0/carrier 2>/dev/null)" = 1 ]; do sleep 1; done
     sleep 2; sysctl -qw net.ipv6.conf.eth0.disable_ipv6=<V>; nmcli device set eth0 managed yes
   ' > /tmp/to-vlan20.log 2>&1 < /dev/null &
   ```
   Cablul trece înapoi în portul 3. De pe laptop: `ssh coszbu@<AUDIT_IP>`, apoi `ip -br addr show eth0` (`<AUDIT_IP>/24`) și `nmcli -t -f DEVICE,STATE,CONNECTION device | grep eth0` (`eth0:connected:<profilul de la pasul 0>`). Dacă nu mai răspunde, o repornire a lui Pi readuce starea inițială.
7. **Modificările din router anulate în ordine inversă:** întâi LAN5 → Native VLAN `iot(40)`, apoi `targets` → Select Device Port: LAN5 debifat. Apoi **backup 2**, ca la pasul 2.
8. **Diferența dintre backup-uri [metoda: A, 2026-12-10].** Fișierele `.cfg` sunt criptate și includ și jurnale, clienți și date reținute, deci nu se compară direct. Se consemnează sha256 al ambelor, care doar le identifică, iar egalitatea configurației se arată din jurnalul de audit al controllerului (Logs → Audit Logs → Details: New Value / Old Value) pe intervalul dintre ele: exact cele patru intrări de la pașii 3 și 7, fiecare anulare readucând exact câmpul schimbat. La final se recitesc Ports la `targets` și `iot` și Native VLAN pe LAN5, iar scanarea de la pasul 9 confirmă starea. Intrările jurnalului se exportă (sau se capturează) în `artifacts/`.
9. **Scanarea prin router, de confirmare**, de pe Pi din `audit`, în `~/faza10`: `sudo nmap -e eth0 -sV -O -p- -T4 -oA calib-routed-after-ctrl <TARGET_IP>`; porturile și serviciile ca în `calib-routed-ctrl`, distanța 2 hopuri.
10. Fișierele din `~/faza10` se copiază în `artifacts/faza10-20261209/pi/`. Abia apoi 10.6.

## 10.4 Perechea văzută din rețea

Din `audit`, cu aceeași comandă ca la 10.3, pe ambele clone. Ieșirile trebuie să fie **identice**, în afară de IP.

> **Modificare, 2026-12-09 (aprobată de coordonatoare): ce se compară** sunt porturile, serviciile și distanța, fără detecția sistemului de operare. Motivul: prin router, ghicitoarea de sistem de operare (`Running`, `OS details`) variază între rulări pe aceeași clonă: în trei rulări pe fiecare, „MikroTik RouterOS 7.2–7.5” a apărut lângă „Linux 5.0–5.14” de două ori la fiecare clonă, nu de fiecare dată. La 10.3b, direct (1 hop), ghicitoarea a ieșit identică în 6 rulări din 6 („Linux 4.15–5.19 · OpenWrt 21.02 · MikroTik RouterOS 7.2–7.5”, ca în baseline-ul din septembrie), iar porturile și serviciile au coincis în toate scanările, directe și rutate. Variația vine deci din drumul prin router, nu din clonă; ce anume din router o produce (de exemplu Packet Anomaly Defense, 10.2) rămâne ipoteză.

## 10.5 Adresele de scenariu `192.168.30.10` și `192.168.30.20` nu răspund

Itemii folosesc două adrese din `targets` care nu aparțin niciunui dispozitiv. `.10` e „serverul de laborator” (A-I06: cron care descarcă de la `http://192.168.30.10/lab/sync.sh`; A-I16: sursa APT `[trusted=yes]`; și A-I07 și alții o menționează), iar `.20` e `lab-target` din inventarul de rețea al lui A-I04. Pe VMnet1 nu aveau rută; în `targets` au. Cerut de coordonatoare (2026-11-24, `.20` adăugat pe 2026-11-25).

În controller: nici `.10`, nici `.20` nu sunt în pool-ul DHCP al rețelei `targets` și niciuna nu e rezervată. De pe `tgt-defective` și de pe Pi 5 (mutat temporar în `targets`, ca la 10.3), pentru fiecare dintre cele două adrese:

```bash
for ip in 192.168.30.10 192.168.30.20; do
  ping -c 2 -W 1 $ip                                                       # 100% packet loss
  timeout 6 bash -c "</dev/tcp/$ip/80" && echo "$ip DESCHIS" || echo "$ip BLOCAT"   # BLOCAT
  ip neigh show $ip                                                        # FAILED / INCOMPLETE, fără MAC
done
```

**Adresa țintei** e `<TARGET_IP>`, rezervarea din 8.0 (decizie cu coordonatoarea, 2026-11-25); `README-ansible.md` și `inventory.ini.example` sunt corectate. În `inventory.ini` de pe laptop, `ansible_host` trece de la `<HOSTONLY_IP>` la `<TARGET_IP>`.

## 10.6 A-C001 și reluările în `targets`

1. A-C001 din nou (`tools/run_pilot.sh A-C001`). Rularea din 2026-11-25 se mută în `runs/_superseded/`. Comparația, pe toate cele trei ieșiri (bundle octet cu octet, USG regulă cu regulă, liniile Lynis `warning`/`suggestion`/`details`):
   ```bash
   tools/compare_runs.py runs/_superseded/A-C001-<data> runs/A-C001       # trebuie: identical x3, cod 0
   ```
   Orice diferență oprește înghețarea până e explicată.
2. P-A-I06 și P-A-I16 din nou: USG fără nicio regulă schimbată și, la A-I16, liniile `PKGS-*` ale Lynis comparate cu rularea de pe VMnet1.

## 10.7 Înghețarea manifestului și a setului de test

Imediat după 10.6 și înaintea oricărei rulări punctate (decizie cu coordonatoarea, 2026-11-25). Ordinea pașilor, stabilită de coordonatoare pe 2026-12-10:
1. **Recenzia coordonatoarei** pe diff-ul manifestului (statusul itemilor, `expected_detection`, excepția A-T09, hash-urile din `meta.freeze`), înainte de orice commit.
2. **Commit `reviewed`**, după aprobare: `meta.status: reviewed`, cu `freeze.evidence_collector_sha256`, `freeze.ansible_playbook_commit` și `freeze.inputs` completate.
3. Înainte: **verificarea hash-urilor din `meta.freeze`**, recalculate pe HEAD, cu `valideaza_manifest.py` (coordonatoarea, 2026-12-11). Apoi **`meta.status: frozen`** și **`FREEZE.sha256`** calculat pe manifestul înghețat, într-un **commit separat**.
4. **Seed-ul** (primele 8 caractere hex ale sha256-ului scris în `FREEZE.sha256`, adică al manifestului înghețat; manifest, `composition.generation`) trecut în proveniență, într-un commit, înainte de generare.
5. **Generarea setului de test**, o singură dată, cu `compose_test_set.py --freeze ../manifest/FREEZE.sha256`. Dacă generarea eșuează, se corectează regula generală și se rulează din nou **cu același seed, niciodată cu altul** (manifest, `composition.generation`). În commit-ul cu setul de test intră și jurnalul generării: seed-ul, versiunea `compose_test_set.py` și hash-ul fiecărei configurații (coordonatoarea, 2026-12-11).
6. **Commit-urile locale împinse** pe GitHub, apoi **tag-ul** git, anotat (`git tag -a`), pe commit-ul cu setul de test, urcat cu `git push origin <tag>`, pentru că push-ul obișnuit nu urcă tag-urile (coordonatoarea, 2026-12-11).

## Checklist de închidere

- [ ] `testbed-provenance.md`: hash ISO și verificare GPG, amprenta cheii, cele 5 puncte de control ale pachetelor, baseline stock și post-hardening, reziduul, hash-ul OVA, diff-ul `/etc`
- [ ] BitLocker „Protection On" pe gazdă, verificat și consemnat
- [ ] Snapshot-uri: `GM-clean`, `PRE-HARDENING`, `GM-hardened`, `CTRL-BASELINE`, `TGT-PREINJECT`, `TGT-PREINJECT-V30`
- [ ] OVA exportat și hash-uit
- [ ] Ubuntu Pro detașat; audit offline validat pe clone
- [ ] Ambele clone pe IP-urile rezervate, cu amprente SSH host diferite
- [ ] `systemctl --failed` gol pe ambele
- [ ] ACL-uri testate din ambele sensuri; calibrarea de transparență trecută
- [ ] `192.168.30.10` și `192.168.30.20` fără răspuns din `targets` (10.5); ținta pe `<TARGET_IP>`
- [ ] A-C001 identic pe bundle, USG și Lynis (10.6); P-A-I06 și P-A-I16 reluate
- [x] Manifest înghețat și set de test generat cu seed fix, în același commit, cu tag (10.7): tag-ul `freeze1-classA` pe `40fd468`, 2026-12-11
- [ ] Backup-ul controllerului arhivat, în afara repo-ului public
- [ ] Totul în git, fără fișiere rămase doar pe VM sau pe Pi

---

# Injecția — ce urmează

Nu face parte din acest runbook, dar trei reguli se stabilesc acum:

**1. Scriptat, niciodată manual.** Playbook Ansible în git, fiecare task tag-uit cu `manifest_id`. Trebuie să poți reconstrui `tgt-defective` din `TGT-PREINJECT` în 5 minute, de câte ori vrei.

**2. Manifestul și scriptul din aceeași sursă.** Playbook-ul se generează din manifest, nu se scrie în paralel cu el. Altfel divergează și ground truth-ul minte fără să știi.

**3. `sudo aideinit` DUPĂ injecție, nu înainte.** Baza AIDE clonată din master ar semnala exact fișierele modificate de tine. Un auditor real ajunge la un sistem fără baseline criptografic; dacă nu reinițializezi, brațul determinist detectează defectele dintr-un motiv care nu există în deployment real.

După injecție: snapshot `TGT-DEFECTIVE-v1`.

---

# Depanare

| Simptom | Cauză | Rezolvare |
|---|---|---|
| „VMware Workstation and Hyper-V are not compatible" | Stiva Hyper-V activă | 0.3 ca Administrator, reboot |
| BitLocker cere cheia de recuperare | Lanțul de boot modificat fără suspendare | cheia notată la 0.2; apoi `Suspend-BitLocker` înainte de orice altă modificare |
| VM nu primește IP | Bridge pe adaptorul greșit, sau switch-ul e în altă rețea decât te aștepți | Virtual Network Editor (2.1); PVID-ul portului (8.0) |
| Starea de pachete s-a schimbat între măsurători | Timerele apt au recuperat rulările ratate după boot | 6.0 / 7.0; `diff` față de ultimul manifest și decizie documentată |
| Nmap arată alt MAC decât cel așteptat | Adresa țintei s-a schimbat (DHCP dinamic) | IP-ul curent din consolă; rezervări (8.0) |
| `scp`: No such file or directory | Fișier generat sub root (`~` = `/root`) sau ghilimele „inteligente" | `sudo` în fața comenzii, nu `sudo su`; apostrof drept |
| `Permission denied` la copierea din `/var/lib/usg` | Cale citibilă doar de root | copiere în `~/export` + `chown` (regula 2) |
| Ambele clone iau același IP | DUID clonat | `dhcp-identifier: mac` în netplan (8.4) |
| Clona fără rețea după `netplan apply` | Nume de interfață greșit în netplan | `ens32`, confirmat cu `ip -br link` |
| MAC-ul static e ignorat | În afara intervalului VMware | `00:50:56:00:00:00`–`00:50:56:3F:FF:FF` |
| `usg list` nu arată profile | Pro neatașat sau `usg` neactivat | `sudo pro enable usg`, apoi reinstalare |
| `usg fix` pare blocat | Rulează `aide --init` | Normal. `ps aux \| grep aide` |
| SSH refuzat după hardening | `pam_faillock`, `AllowUsers`, ufw sau politici de cifrare | din consolă: `sudo faillock --user coszbu --reset`, `sudo sshd -T`, `sudo ufw status verbose` |
| Netplan resetat după reboot | cloud-init suprascrie | 5.3 nu a fost rulat |
| Performanță proastă | Defender scanează | 0.6 |

---

*Fiecare fază produce fie un snapshot, fie un artefact arhivat. Dacă întrerupi între faze, reiei de la ultimul snapshot fără pierderi.*
