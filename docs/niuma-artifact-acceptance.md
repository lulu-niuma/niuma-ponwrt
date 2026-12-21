# TYFZA1 NiuMa PassWall test acceptance

As of 2026-12-21 UTC:

- Upstream-aligned main baseline: https://github.com/lulu-niuma/niuma-ponwrt/actions/runs/50816924245
- Current PassWall/Xray full build: https://github.com/lulu-niuma/niuma-ponwrt/actions/runs/50819566336 (older commit d995ab0aa198038e32b9be583d4f98992cc4f5f5; the new checks are NOT present in this running job).
- Offline audit synthetic tests: https://github.com/lulu-niuma/niuma-ponwrt/actions/runs/50824215538 (6/6 passed).

When the current full builds finish, inspect the actual job conclusion and artifacts first. Do not rerun the full build only to add the offline check. For the PassWall artifact, download the firmware-and-build-log artifact from the successful run into a temporary directory, then use the current branch's script:

    python3 scripts/verify_niuma_artifact.py <directory-containing-release-files>

Requires Python 3 and squashfs-tools. The audit checks SHA256SUMS, board CONTROL, kernel/root consistency with sysupgrade tar, FIT header and 6 MiB loader limit, SquashFS listing, PassWall/Xray/Chinese translation presence and absence of selected redundant proxy files. Synthetic tests exercise valid fixture, missing core, duplicate core, missing translation, bad checksum and mismatched root. This is not a signature-authenticity check or a real-device test.

Future builds of configs/tyfza1-passwall1-xray.config on this branch check required package selections after defconfig and run the artifact audit before being considered successful. This branch rejects publishing and must use build_only=true. Main remains aligned with the original author.

Before actual flashing: save config backups locally; verify the genuine target hardware, firmware provenance and signature compatibility; use the device's non-writing sysupgrade -T capacity/board check. The upstream UBI layout reserves at least 16 MiB writable data and accounts for bad blocks; actual capacity is device-specific. Do not assume the NAND label implies usable rootfs capacity. No forced upgrade, no U-Boot/calibration changes, no automatic flashing. Only after these checks and explicit physical-device test approval should boot, PON registration, WAN/PPPoE, Wi-Fi, LAN, DNS, routing, hardware offload, CPU and memory be measured. No private credentials in public artifacts or issue logs.

If either build fails, examine the earliest actual error in its logs and fix the isolated branch as applicable. Do not promote a successful compile alone to a verified release.

## Dependency preflight

The branch now has a separate Resolve TYFZA1 package dependencies workflow (.github/workflows/check-package-resolution.yml). It prepares the pinned OpenWrt tree, applies the unchanged RTL9617C overlay, loads the pinned package feeds and runs make defconfig without compiling an image. It checks the resolved PassWall/Xray/Chinese translation, PON and nftables package selection, and rejects unintended duplicate cores. It retains source/feed/defconfig logs and the resolved configuration. First run: https://github.com/lulu-niuma/niuma-ponwrt/actions/runs/50825112256 . A successful preflight is not proof of compilation, rootfs capacity, FIT authenticity or device operation. Existing full builds remain untouched.

## 2026-12-21 preflight result

Run 50825112256 completed successfully. The actual resolved config includes PassWall, its Chinese translation, Xray, PON control, dnsmasq-full, ip-full, nft socket and tproxy modules; the six unwanted core/helper packages checked are not built-in. Initial feed scanning emitted dependency warnings, so this is a configuration result, not proof all packages compile. Artifact 17448775644 contains the resolved configuration and logs. The platform's independent artifact audit workflow is available at https://github.com/lulu-niuma/niuma-openwrt/actions/workflows/audit-tyfza1.yml; use the passwall-firmware target only after the original full run completes successfully. It does not trigger any firmware rebuild.

## Baseline comparison

The updated verifier accepts only the exact rootfs or its upstream 1024-byte zero padding and checks the baseline separately from the PassWall profile. Synthetic tests (10 total) passed in run https://github.com/lulu-niuma/niuma-ponwrt/actions/runs/50827388464 . The platform audit workflow now accepts compare-firmware; once both pinned full builds are successful, it downloads both outputs and reports actual kernel, rootfs and sysupgrade size differences. Actual comparison and on-device storage check remain pending. Do not rebuild solely for this comparison.
