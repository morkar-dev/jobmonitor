# Job Monitor shortcuts. Run `make` (or `make help`) to list them.
#
# macOS has make built in (it comes with the Xcode command-line tools;
# run `xcode-select --install` if `make` is missing). Windows doesn't:
# install it once with `winget install ezwinports.make`, then open a new
# PowerShell window.
#
# The schedule time is local time, HH:MM, default 09:00. Override it per
# command, e.g.  make renew-mac TIME=07:30

TIME ?= 09:00
MAC_PYTHON ?= python3

HOUR := $(word 1,$(subst :, ,$(TIME)))
MINUTE := $(word 2,$(subst :, ,$(TIME)))

PS := powershell -NoProfile -ExecutionPolicy Bypass
LOG := logs/run_daily.log

.DEFAULT_GOAL := help
.PHONY: help first-mac first-windows test-mac test-windows renew-mac renew-windows

help:
	@echo "make first-mac        first-time setup on macOS, install the daily job, run once"
	@echo "make first-windows    first-time setup on Windows, install the daily task, run once"
	@echo "make test-mac         run the scheduled launchd job now and follow its log"
	@echo "make test-windows     run the scheduled task now and follow its log"
	@echo "make renew-mac        reinstall the launchd job (e.g. after moving the repo or to change TIME)"
	@echo "make renew-windows    re-register the scheduled task (same, on Windows)"
	@echo ""
	@echo "Daily time is $(TIME) local time; change with TIME=HH:MM, e.g. make renew-mac TIME=07:30"

# ---- macOS -----------------------------------------------------------

first-mac:
	@$(MAC_PYTHON) -c 'import sys; sys.exit(sys.version_info < (3, 11))' || \
		{ echo "Need Python 3.11+ as '$(MAC_PYTHON)' (brew install python@3.12, or pass MAC_PYTHON=...)"; exit 1; }
	@[ -x venv/bin/python ] || $(MAC_PYTHON) -m venv venv
	venv/bin/python -m pip install --upgrade pip
	venv/bin/python -m pip install -r requirements.txt
	venv/bin/python -m playwright install chromium
	@[ -f .env ] || { cp .env.example .env; echo "Created .env from .env.example"; }
	./scheduling/install_macos.sh $(HOUR) $(MINUTE)
	@echo "First run (creates the seen-jobs baseline; takes a while)..."
	@mkdir -p logs
	./run_daily.sh 2>&1 | tee -a $(LOG)

test-mac:
	@mkdir -p logs
	launchctl kickstart -k gui/$$(id -u)/com.jobmonitor.daily
	@echo "Following $(LOG) -- press Ctrl+C to stop watching (the run keeps going)."
	tail -n 20 -f $(LOG)

renew-mac:
	./scheduling/install_macos.sh --uninstall
	./scheduling/install_macos.sh $(HOUR) $(MINUTE)

# ---- Windows ---------------------------------------------------------

first-windows:
	$(PS) -File scheduling/setup_windows.ps1
	$(PS) -File scheduling/install_windows.ps1 -Time $(TIME)
	@echo "First run (creates the seen-jobs baseline; takes a while)..."
	$(PS) -File run_daily.ps1

test-windows:
	$(PS) -Command "New-Item -ItemType Directory -Force logs | Out-Null; Start-ScheduledTask -TaskName JobMonitorDaily; Start-Sleep 3; Write-Output 'Following $(LOG) -- press Ctrl+C to stop watching (the run keeps going).'; Get-Content $(LOG) -Tail 20 -Wait"

renew-windows:
	$(PS) -File scheduling/install_windows.ps1 -Uninstall
	$(PS) -File scheduling/install_windows.ps1 -Time $(TIME)
