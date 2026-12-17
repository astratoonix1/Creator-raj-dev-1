# ==================================================================
#  Raj Dev  |  Telegram: @raj_dev_01  |  GitHub: rajdev9101
#  Updates: t.me/raj_update_channel  |  Support: t.me/raj_support_group
# ==================================================================

def human_size(bytes, units=[' bytes','KB','MB','GB','TB', 'PB', 'EB']):
    """ Returns a human readable string representation of bytes """
    return str(bytes) + units[0] if int(bytes) < 1024 else human_size(int(bytes)>>10, units[1:])
