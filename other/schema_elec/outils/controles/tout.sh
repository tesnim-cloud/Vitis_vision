#!/bin/sh
# Copié de TTK (v39) et adapté à Vitis le 30/11/2026 : génère un essai et lance tous les contrôles.
# Usage (depuis n'importe où) : sh schema_elec/outils/controles/tout.sh <sortie.xrs> [JJ/MM/AAAA]
# Attendu : 0 problème, 0 erreur au verifier, total 0 aux chevauchements, cadres 0, textes 0, 0 doublon, symboles 0.
# Numéros de fil : contrôlés seulement quand le schéma est numéroté (section ¤#Numero¤ présente, VITIS_NUMEROTES = folios).
R="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$1"; C="$R/outils/controles"
cd "$R/outils" || exit 1
export PYTHONIOENCODING=utf-8 VITIS_LIB="${VITIS_LIB:-C:\Users\Public\Documents\Elec-CAO\sym_electrotech}" VITIS_DATE="${2:-$(date +%d/%m/%Y)}"
python vitis_schema.py "$OUT" | tail -4
echo "=== verifier"; python xrs_tool.py verifier "$OUT" | sed -n 3p
echo "=== chevauchements (élargi)"; python xrs_chevauchements.py "$OUT" | tail -15
if grep -q "¤#Numero¤" "$OUT" && [ -n "$VITIS_NUMEROTES" ]; then
  echo "=== numeros"; python xrs_numeros.py "$OUT" "$VITIS_NUMEROTES" | head -5
else
  echo "=== numeros : schéma pas encore numéroté (non contrôlé)"
fi
echo "=== cadres"; python "$C/cadres.py" "$OUT" | tail -3
echo "=== textes hors 10-69"; python "$C/textes.py" "$OUT" "${VITIS_FOLIOS_TEXTE:-01,02,03,70,80,90}" | tail -3
echo "=== bornes"; python "$C/bornes.py" "$OUT" | head -4
echo "=== symboles CUSTOM"; python "$C/symboles.py" | tail -3
