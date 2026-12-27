"""Product-owned reboot sequence and the condition awaited by recovery checks."""
import time
from fone_testing.platforms.linux.client import Linux, LinuxIdentity
from fone_testing.runtime.errors import Failure
from fone_testing.runtime.steps import step
from tests.linux.boot.assertions import valid_boot_id


@step('Restart Linux and wait for a new boot ID')
def reboot_linux(linux: Linux, old_boot: str, reporting, *, timeout: int = 240) -> LinuxIdentity:
    if not valid_boot_id(old_boot):
        raise AssertionError('Missing Linux boot ID before reboot')
    linux.request_reboot()
    deadline = min(linux.resources.deadline, time.time() + timeout)
    last_error = None
    while (remaining := deadline - time.time()) > 0:
        time.sleep(min(5, remaining))
        if time.time() >= deadline:
            break
        try:
            observed = linux.identity('after-reboot')
        except Failure as error:
            last_error = error
            continue
        if valid_boot_id(observed.boot_id) and observed.boot_id != old_boot:
            return observed
    raise AssertionError('Linux did not return a new boot ID within the reboot budget') from last_error
