# bash completion for the supported bc250 multicall interface.
_bc250_complete() {
  local cur prev command advanced options
  COMPREPLY=()
  cur="${COMP_WORDS[COMP_CWORD]}"
  prev="${COMP_WORDS[COMP_CWORD-1]:-}"
  command="${COMP_WORDS[1]:-}"

  if (( COMP_CWORD == 1 )); then
    COMPREPLY=( $(compgen -W 'advanced document health install maintenance model ocr reset status storage support-bundle verify version help --help --version' -- "$cur") )
    return 0
  fi

  case "$command" in
    version)
      COMPREPLY=( $(compgen -W '--json --short' -- "$cur") )
      ;;
    status|health)
      COMPREPLY=( $(compgen -W '--json' -- "$cur") )
      ;;
    verify)
      COMPREPLY=( $(compgen -W '--summary --owui-token-file' -- "$cur") )
      ;;
    model)
      if (( COMP_CWORD == 2 )); then
        COMPREPLY=( $(compgen -W 'list status path install apply refresh unregister remove purge-retired inspect' -- "$cur") )
      fi
      ;;
    document)
      if (( COMP_CWORD == 2 )); then
        COMPREPLY=( $(compgen -W 'init prepare-batch review validate activate supersede status ingest' -- "$cur") )
      elif [[ "${COMP_WORDS[2]:-}" == ingest ]]; then
        options='--url --token-file --timeout --allow-remote --allow-confidential-remote'
        case " ${COMP_WORDS[*]} " in
          *" --prune "*|*" --adopt-reindexed "*) ;;
          *) options+=' --prune --adopt-reindexed' ;;
        esac
        COMPREPLY=( $(compgen -W "$options" -- "$cur") )
      elif [[ "${COMP_WORDS[2]:-}" == status ]]; then
        COMPREPLY=( $(compgen -W '--verbose --knowledge --url --token-file --timeout --allow-remote --allow-confidential-remote' -- "$cur") )
      elif [[ "${COMP_WORDS[2]:-}" == validate ]]; then
        COMPREPLY=( $(compgen -W '--include-working' -- "$cur") )
      elif [[ "${COMP_WORDS[2]:-}" == activate ]]; then
        COMPREPLY=( $(compgen -W '--all-ready --yes' -- "$cur") )
      elif [[ "${COMP_WORDS[2]:-}" == review ]]; then
        options='--all'
        case " ${COMP_WORDS[*]} " in
          *" --full-body "*|*" --metadata-only "*) ;;
          *) options+=' --full-body --metadata-only' ;;
        esac
        COMPREPLY=( $(compgen -W "$options" -- "$cur") )
      elif [[ "${COMP_WORDS[2]:-}" == prepare-batch ]]; then
        COMPREPLY=( $(compgen -W '--model --agent-url --max-chars --dry-run' -- "$cur") )
      fi
      ;;
    maintenance)
      (( COMP_CWORD == 2 )) && COMPREPLY=( $(compgen -W 'setup status contract companion backup-export request-shutdown run clean-cache disable' -- "$cur") )
      if (( COMP_CWORD == 3 )); then
        case "${COMP_WORDS[2]}" in
          setup) COMPREPLY=( $(compgen -W '--defaults' -- "$cur") ) ;;
          run) COMPREPLY=( $(compgen -W 'backup prune all' -- "$cur") ) ;;
          companion|backup-export) COMPREPLY=( $(compgen -W 'status enable' -- "$cur") ) ;;
        esac
      fi
      ;;
    storage)
      (( COMP_CWORD == 2 )) && COMPREPLY=( $(compgen -W 'status dedupe prune-sources' -- "$cur") )
      if (( COMP_CWORD == 3 )); then
        case "${COMP_WORDS[2]}" in
          dedupe|prune-sources) COMPREPLY=( $(compgen -W '--yes' -- "$cur") ) ;;
        esac
      fi
      ;;
    ocr)
      (( COMP_CWORD == 2 )) && COMPREPLY=( $(compgen -W 'list status install show test' -- "$cur") )
      if (( COMP_CWORD == 3 )); then
        case "${COMP_WORDS[2]}" in
          status|install|show|test) COMPREPLY=( $(compgen -W 'glm ovis' -- "$cur") ) ;;
        esac
      fi
      ;;
    advanced)
      advanced="${COMP_WORDS[2]:-}"
      if (( COMP_CWORD == 2 )); then
        COMPREPLY=( $(compgen -W 'agent benchmark code mtp ollama-profile openwebui qualification resilience revalidate' -- "$cur") )
        return 0
      fi
      case "$advanced" in
        agent)
          (( COMP_CWORD == 3 )) && COMPREPLY=( $(compgen -W 'list status prepare topology enter leave normal' -- "$cur") )
          ;;
        mtp)
          (( COMP_CWORD == 3 )) && COMPREPLY=( $(compgen -W 'list status prepare run compare' -- "$cur") )
          ;;
        code)
          (( COMP_CWORD == 3 )) && COMPREPLY=( $(compgen -W 'run commit review' -- "$cur") )
          ;;
        qualification)
          (( COMP_CWORD == 3 )) && COMPREPLY=( $(compgen -W 'capture list clean' -- "$cur") )
          ;;
        resilience)
          (( COMP_CWORD == 3 )) && COMPREPLY=( $(compgen -W 'start resume status' -- "$cur") )
          ;;
        ollama-profile)
          (( COMP_CWORD == 3 )) && COMPREPLY=( $(compgen -W 'status balanced reset' -- "$cur") )
          ;;
        openwebui)
          (( COMP_CWORD == 3 )) && COMPREPLY=( $(compgen -W 'init apply status save-key' -- "$cur") )
          if (( COMP_CWORD >= 4 )); then
            options='--url --token-file --owui-token-file'
            case "${COMP_WORDS[3]}" in
              init|apply) options+=' --save-default-token --verbose' ;;
              status) options+=' --verbose' ;;
            esac
            COMPREPLY=( $(compgen -W "$options" -- "$cur") )
          fi
          ;;
        benchmark)
          (( COMP_CWORD == 3 )) && COMPREPLY=( $(compgen -W 'generation embeddings ocr task agent usecase translation rag-cycle rag-quality rescore adjudication-summary campaign concurrency num-batch owui-translation owui-rag owui-embedding-batch owui-chunk-min owui-system-context parity' -- "$cur") )
          if (( COMP_CWORD == 4 )) && [[ "${COMP_WORDS[3]}" == campaign ]]; then
            COMPREPLY=( $(compgen -W 'audit corpus-inventory corpus-validate tika-extract gold-validate retrieval-score retrieval-compare retrieval-freeze fixed-export fixed-replay' -- "$cur") )
          fi
          ;;
      esac
      ;;
  esac

  case "$prev" in
    --campaign-dir|--output|--output-dir|--candidate-rpm|--source-artifact|--token-file|--owui-token-file)
      COMPREPLY=( $(compgen -f -- "$cur") )
      ;;
  esac
  return 0
}
complete -F _bc250_complete bc250
