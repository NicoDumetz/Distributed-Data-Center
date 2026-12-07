confirmDatabaseReset() {
    local database_name="$1"
    local assume_yes="${2:-false}"
    local confirmation
    echo "Target databases: '$database_name' on DBMS1 and '$database_name' on DBMS2."
    if [[ "$assume_yes" == "true" ]]; then
        echo "Non-interactive confirmation accepted via --yes."
        return 0
    fi
    if [[ ! -t 0 ]]; then
        echo "Refusing non-interactive reset without the explicit --yes option." >&2
        return 1
    fi
    read -r -p "Type 'RESET $database_name on DBMS1 and DBMS2' to continue: " confirmation
    [[ "$confirmation" == "RESET $database_name on DBMS1 and DBMS2" ]] || {
        echo "Reset cancelled." >&2
        return 1
    }
}
