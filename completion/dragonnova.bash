# bash completion for dragonnova — source from ~/.bashrc or install to
# ~/.local/share/bash-completion/completions/dragonnova
_dragonnova() {
    local cur prev opts
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    opts="-h --help -p --prompt -b --backend -m --model -n --tokens -t --threads \
          --temp --topk -V --version --list-models --json"
    case "$prev" in
        -b|--backend)
            COMPREPLY=( $(compgen -W "cpu gpu ollama" -- "$cur") ); return 0 ;;
        -m|--model)
            local models
            models=$(ollama list 2>/dev/null | awk 'NR>1{print $1}')
            COMPREPLY=( $(compgen -W "$models" -- "$cur") ); return 0 ;;
        -n|--tokens|-t|--threads|--temp|--topk)
            return 0 ;;
    esac
    COMPREPLY=( $(compgen -W "$opts" -- "$cur") )
    return 0
}
complete -F _dragonnova dragonnova