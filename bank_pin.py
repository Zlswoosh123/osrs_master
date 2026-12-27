"""
Store bank PINs in Windows Credential Manager (encrypted to your Windows login), so the
scripts can type them with RuneLite's keyboard bank-PIN option. The PIN is never written
to a file, a log, the console or git.

    python bank_pin.py set <account>      # asks for the PIN (not shown as you type)
    python bank_pin.py remove <account>
    python bank_pin.py list               # account names only, never PINs

Needs the keyring package once per VM:  pip install keyring
<account> is the name you use in rotate.py (e.g. ChefBoyR2D2).
"""
import getpass
import sys

SERVICE = 'osrs_master_bank_pin'
INDEX = '__accounts__'          # names that have a PIN stored (not secret)


def _keyring():
    try:
        import keyring
    except ImportError:
        print('The keyring package is missing - run:  pip install keyring')
        sys.exit(1)
    return keyring


def stored_accounts():
    names = _keyring().get_password(SERVICE, INDEX) or ''
    return [n for n in names.split(',') if n]


def get_pin(account):
    return _keyring().get_password(SERVICE, account)


def _set_index(names):
    _keyring().set_password(SERVICE, INDEX, ','.join(sorted(set(names))))


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ('set', 'remove', 'list'):
        print(__doc__)
        return
    action = sys.argv[1]
    if action == 'list':
        names = stored_accounts()
        print('PIN stored for: ' + (', '.join(names) if names else '(none)'))
        return
    if len(sys.argv) < 3:
        print(f'Usage: python bank_pin.py {action} <account>')
        return
    account = sys.argv[2]
    if action == 'remove':
        try:
            _keyring().delete_password(SERVICE, account)
        except Exception:
            pass
        _set_index([n for n in stored_accounts() if n != account])
        print(f'Removed the PIN for {account}.')
        return
    pin = getpass.getpass(f'Bank PIN for {account} (4 digits, not shown): ').strip()
    again = getpass.getpass('Type it again: ').strip()
    if pin != again:
        print('They did not match - nothing saved.')
        return
    if len(pin) != 4 or not pin.isdigit():
        print('A bank PIN is 4 digits - nothing saved.')
        return
    _keyring().set_password(SERVICE, account, pin)
    _set_index(stored_accounts() + [account])
    print(f'Saved the PIN for {account} in Windows Credential Manager.')


if __name__ == '__main__':
    main()
