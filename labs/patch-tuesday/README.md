# Patch lab

Every month this lab installs the new cumulative update on Windows Server 2016, 2019, 2022 and 2025 and publishes what changes. It runs on the free machines of GitHub Actions. The results are at <https://consolaabierta.com/en/windows-server-patch-tests/>.

## What it does

1. It downloads the Windows Server evaluation copy and the updates from Microsoft.
2. It installs last month's update and sets up a small company on one server: domain, DNS, DHCP, a shared folder, two websites, a printer and a task with its own account.
3. It runs 24 tests and writes down settings, ports, services and errors. It does this twice, with a restart in between, to know what changes by itself.
4. It installs the new update, restarts and repeats the tests.
5. It removes the update and repeats the tests again.
6. `compare.py` turns that into a verdict with fixed rules, and `build-patch-tests.py` builds the page.

A "wait" verdict is published only when two separate machines agree.

## Limits

- One small virtual machine. No clusters, Hyper-V, SQL Server, Exchange or other vendors' programs.
- The times compare one update with another. They do not predict your downtime.
- The verdict is not a guarantee. Test on a server of yours first.

- Some restarts of the 2016 and 2019 machines stop at the Windows logo, with or without an update. The lab presses reset when that happens and the result says so when it happened with the update under test.

## End date

Microsoft evaluation copies last 180 days. The lab uses them only for testing, does not extend the period and stops after 27 June 2027 (`LAST_DAY` in `vm/lab.py`).

## Run it

You need Linux with KVM, about 60 GB of free disk and the packages listed in `.github/workflows/patch-lab.yml`:

```bash
sudo python3 vm/lab.py 2022 raw/2022.json
python3 compare.py raw/2022.json results
```

The machine is thrown away at the end. The password of its accounts is random and changes in every run.
