#!/bin/bash
# vim: sw=4 et

set -e

condition_for_install=1
if [[ \
    -f "$(which git 2>/dev/null)" && \
    -f "$(which zsh 2>/dev/null)" && \
    -f "$(which python3 2>/dev/null)"
    ]]; then

    condition_for_install=0
fi

if [[ ${condition_for_install} -eq 0 ]]; then
    pushd "$HOME" >/dev/null
        mkdir -pv "$HOME/bin"
        echo "git clone https://git.compilenix.org/CompileNix/dotfiles.git \"$HOME/dotfiles\""
        git clone https://git.compilenix.org/CompileNix/dotfiles.git "$HOME/dotfiles"
        pushd "$HOME/dotfiles" >/dev/null
            ./update.sh
        popd >/dev/null
        zsh_path="$(which zsh)"
        user_name="$(id -un)"
        current_shell="$(getent passwd "$user_name" 2>/dev/null | cut -d: -f7)"
        current_shell="${current_shell:-$SHELL}"
        if [[ "${current_shell##*/}" == "zsh" ]]; then
            echo "default shell of $user_name is already $current_shell"
        else
            echo "default shell of $user_name is ${current_shell:-unknown}"
            # no answer (enter, or no input available) means yes
            answer=""
            read -r -p "Switch it to $zsh_path? [Y/n] " answer || true
            case "$answer" in
                ""|[Yy]*)
                    if ! chsh -s "$zsh_path"; then
                        echo "could not change the default shell, retry with: sudo chsh -s \"$zsh_path\" \"$user_name\""
                    fi
                    ;;
                *)
                    echo "keeping ${current_shell:-the current shell}"
                    ;;
            esac
        fi
    popd >/dev/null
else
    echo "one or more of the following dependencies are not installed: git, zsh, python3"
    exit 1
fi

set +e

