#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Fail before touching an existing checkout, even from a stale local script.
printf 'Cetus supports OrangeFox R12.1 only. Use tools/sync_orangefox.sh in a dedicated directory.\n' >&2
exit 2
