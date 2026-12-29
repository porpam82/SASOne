# Inline multi-select tiers. Reuses the environment menu's terminal handling.
# No dialog/whiptail, alternate screen, Python or installation dependencies.

tiers_menu_label() {
  case $1 in
    1) TM_LABEL='Metadata — (SAS Metadata Server)';;
    2) TM_LABEL='Compute — (Workspace, Batch, Stored Process — non-Grid / standalone Compute)';;
    3) TM_LABEL='Middle Tier — (SAS Web Application Server, Apache HTTP)';;
    4) TM_LABEL='Grid Control / Management — (LSF Master, Process Manager / PSS)';;
    5) TM_LABEL='Grid Node — (Grid Compute / LSF execution host — includes Compute)';;
    6) TM_LABEL='Visual Analytics / LASR — (VA / VAAR / LASR server)';;
    7) TM_LABEL='Single Machine (All-in-One) — (All tiers on this single host — exclusive)';;
  esac
}

tiers_number_menu() {
  section 'Which server tiers are present?'
  say 'Select all SAS tiers installed on THIS server. You can choose more than one by separating numbers with commas (for example: 1,4 or 1,2,4). Choose 7 only for a Single Machine deployment.'
  say ''
  for tm_index in 1 2 3 4 5 6 7; do
    tiers_menu_label "$tm_index"
    say "$tm_index $TM_LABEL"
  done
  say '0 Exit'
  while :; do
    prompt 'Server tiers (1-7; for example 1,2): '
    case $ANSWER in q|Q) exit 0;; esac
    parse_menu_roles "$ANSWER" && return 0
    say 'Invalid selection. Choose 1 to 7, separated by commas; 0 to exit.'
  done
}

tiers_menu_selected() {
  case ,$ENV_MENU_SELECTED, in *,"$1",*) return 0;; *) return 1;; esac
}

tiers_menu_toggle() {
  tm_toggled=$1 tm_updated=
  if [ "$tm_toggled" = 7 ]; then
    if tiers_menu_selected 7; then ENV_MENU_SELECTED=; else ENV_MENU_SELECTED=7; fi
    return
  fi
  case ,$ENV_MENU_SELECTED, in *,7,*) ENV_MENU_SELECTED=;; esac
  # Canonical numeric order; every combination has the same parser as the
  # plain menu. Selecting several tiers never implies All in One by itself.
  for tm_choice in 1 2 3 4 5 6 7; do
    if tiers_menu_selected "$tm_choice"; then
      [ "$tm_choice" != "$tm_toggled" ] || continue
    else
      [ "$tm_choice" = "$tm_toggled" ] || continue
    fi
    tm_updated=${tm_updated:+$tm_updated,}$tm_choice
  done
  ENV_MENU_SELECTED=$tm_updated
  if [ -n "$ENV_MENU_SELECTED" ]; then ENV_MENU_MESSAGE='Press Enter or choose Confirm to continue.'
  else ENV_MENU_MESSAGE='Select one or more tiers. Press Enter to confirm.'; fi
}

tiers_menu_draw() {
  if [ "$ENV_MENU_DRAWN" = yes ]; then printf '\033[16A\r' >&2; else printf '\r' >&2; fi
  tm_help='Press numbers to select or clear [x].'
  [ "$ENV_MENU_MOUSE" != yes ] || tm_help='Click rows or press numbers to select or clear [x].'
  printf '\033[2K%s\r\n\033[2K\r\n\033[2K%s\r\n\033[2K%s\r\n\033[2K\r\n' \
    '--- Which server tiers are present? ---' 'Select all SAS tiers installed on THIS server (you may toggle multiple options; 7 is exclusive for Single Machine).' \
    'Arrows: move | Space or x: select | Enter: confirm' >&2
  for tm_index in 1 2 3 4 5 6 7; do
    tiers_menu_label "$tm_index"
    tm_mark=' ' tm_cursor=' '
    if tiers_menu_selected "$tm_index"; then tm_mark=x; fi
    [ "$ENV_MENU_FOCUS" != "$tm_index" ] || tm_cursor='>'
    printf '\033[2K%s %s [%s] %s\r\n' "$tm_cursor" "$tm_index" "$tm_mark" "$TM_LABEL" >&2
  done
  printf '\033[2K\r\n\033[2K%s\r\n\033[2K%s\r\n\033[2K\r\n\033[2K%s\r' \
    '  [ Confirm ]' '  0 Number menu | q Exit' "$ENV_MENU_MESSAGE" >&2
  ENV_MENU_DRAWN=yes
}

tiers_mouse_menu() {
  TTY_STATE=$(stty -g) || return 1
  stty -echo -icanon isig icrnl min 0 time 2 || { environment_menu_restore || fail 'Unable to restore the terminal.'; return 1; }
  S94_MENU_ACTIVE=yes
  ENV_MENU_DRAWN=no ENV_MENU_PENDING=
  ENV_MENU_ESCAPE=$(printf '\033') ENV_MENU_EOT=$(printf '\004')
  ENV_MENU_SELECTED= ENV_MENU_FOCUS=1 ENV_MENU_CONFIRM_ARMED=no
  environment_menu_size || { environment_menu_restore; return 1; }
  ENV_MENU_DRAW_ROWS=$ENV_MENU_ROWS ENV_MENU_DRAW_COLUMNS=$ENV_MENU_COLUMNS
  printf '\n' >&2
  environment_cursor_position
  [ "$ENV_MENU_MOUSE" != yes ] || printf '\033[?1000h\033[?1006h' >&2
  ENV_MENU_MESSAGE='Select one or more tiers. Press Enter to confirm.'
  while :; do
    if ! environment_menu_same_size; then
      environment_menu_restore || fail 'Unable to restore the terminal.'
      return 1
    fi
    tiers_menu_draw
    environment_read_key
    if ! environment_menu_same_size; then
      environment_menu_restore || fail 'Unable to restore the terminal.'
      return 1
    fi
    case $ENV_MENU_KEY in
      mouse) environment_mouse_click;;
      1|2|3|4|5|6|7)
        ENV_MENU_FOCUS=$ENV_MENU_KEY; tiers_menu_toggle "$ENV_MENU_KEY";;
      up) [ "$ENV_MENU_FOCUS" -le 1 ] || ENV_MENU_FOCUS=$((ENV_MENU_FOCUS-1));;
      down) [ "$ENV_MENU_FOCUS" -ge 7 ] || ENV_MENU_FOCUS=$((ENV_MENU_FOCUS+1));;
      ' '|x|X) tiers_menu_toggle "$ENV_MENU_FOCUS";;
      "$NL") ENV_MENU_KEY=confirm;;
      0|plain)
        environment_menu_restore || fail 'Unable to restore the terminal.'
        return 1;;
      q|Q|"$ENV_MENU_EOT")
        environment_menu_restore || fail 'Unable to restore the terminal.'
        say 'Collection cancelled during tier selection.'; exit 0;;
    esac
    if [ "$ENV_MENU_KEY" = confirm ]; then
      if [ -z "$ENV_MENU_SELECTED" ]; then
        ENV_MENU_MESSAGE='Select at least one tier.'
        continue
      fi
      environment_menu_restore || fail 'Unable to restore the terminal.'
      parse_menu_roles "$ENV_MENU_SELECTED" || fail 'Invalid tier selection.'
      return 0
    fi
  done
}

select_tiers() {
  ENV_MENU_KIND=tiers ENV_MENU_LINES=17 ENV_MENU_CHOICES=7 ENV_MENU_CLICK_COLUMNS=45
  if environment_mouse_available; then
    tiers_mouse_menu || tiers_number_menu
  else
    tiers_number_menu
  fi
}
