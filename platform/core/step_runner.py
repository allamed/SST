"""Orchestrateur générique des sous-onglets pédagogiques.

Déroule le pattern type d'une étape :
    ① Entrées (période locale + sélecteurs d'artefact + aperçu fichiers
       + panneau de validation réactif)
    ② Méthode (formule LaTeX + paragraphe)
    bouton « Lancer le calcul » (désactivé si validation en erreur)
    ③ Étapes intermédiaires (uniquement si Mode pédagogique ON)
    ④ Résultat (invalidé si le contexte change)
"""

from __future__ import annotations

import streamlit as st

from core.pedagogy import render_method, render_validation_panel, step_card
from core.persistence import find_latest_run_for
from core.step_spec import RunContext, StepSpec
from core.ui_artifact import render_artifact_picker
from core.ui_period import render_local_period
from core.ui_sidebar import SidebarState
from core.validation import ValidationReport


def run(spec: StepSpec, sidebar: SidebarState) -> None:
    """Rend le sous-onglet pour `spec` en se basant sur l'état sidebar."""
    pedagogy_mode = bool(st.session_state.get("pedagogy_mode", True))

    # ─── ① Entrées ────────────────────────────────────────────────────────
    with step_card(1, "Entrées"):
        start, end, _use_sb = render_local_period(
            sidebar.period,
            sidebar.available_period,
            key=spec.step_id,
            granularity=spec.period_granularity,
        )

        upstream: dict = {}
        for kind in spec.needs_upstream:
            canonical = spec.canonical_artifact_dirs.get(kind)
            if canonical is None:
                st.error(
                    f"Dossier canonique manquant pour l'artefact « {kind} »."
                )
                upstream[kind] = None
                continue
            upstream[kind] = render_artifact_picker(
                kind, canonical, key=f"{spec.step_id}:{kind}"
            )

        ctx = RunContext(
            sidebar=sidebar,
            local_period=(start, end),
            upstream=upstream,
            pedagogy_mode=pedagogy_mode,
        )

        if spec.render_inputs_preview is not None:
            spec.render_inputs_preview(ctx)

        # Validation réactive
        checks = spec.build_checks(ctx) if spec.build_checks else []
        report = ValidationReport(checks)
        render_validation_panel(report)

    # Hash composite : ctx + paramètres SPEC (seuil, percentiles…).
    ctx_hash = ctx.hash()
    if spec.params_signature is not None:
        try:
            ctx_hash = f"{ctx_hash}_{spec.params_signature()}"
        except Exception:
            # Si la signature plante on garde le hash de base.
            pass

    # ─── ② Méthode ────────────────────────────────────────────────────────
    with step_card(2, "Méthode"):
        render_method(spec.method_latex, spec.method_blurb)

    # ─── Bouton Lancer ────────────────────────────────────────────────────
    missing_upstream = any(
        upstream.get(k) is None for k in spec.needs_upstream
    )
    disabled = report.has_error or missing_upstream
    btn_key = f"{spec.step_id}:run"

    if st.button(
        "Lancer le calcul",
        disabled=disabled,
        type="primary",
        key=btn_key,
        help=(
            "Activez « Mode pédagogique » dans la sidebar pour voir les étapes "
            "intermédiaires." if not pedagogy_mode else None
        ),
    ):
        if spec.compute is None:
            st.error("Aucune fonction de calcul définie pour cette étape.")
        else:
            try:
                result = spec.compute(ctx)
                st.session_state[f"{spec.step_id}:result"] = (ctx_hash, result)
            except Exception as e:  # noqa: BLE001
                st.error(f"Échec du calcul : {e}")

    # ─── ③ Étapes intermédiaires (mode pédagogique uniquement) ────────────
    if pedagogy_mode and spec.render_intermediate is not None:
        with step_card(3, "Étapes intermédiaires"):
            spec.render_intermediate(ctx)

    # ─── Restauration disque si la session a perdu son state ──────────────
    stored = st.session_state.get(f"{spec.step_id}:result")
    if (
        (stored is None or stored[0] != ctx_hash)
        and spec.restore_from_disk is not None
        and not disabled
    ):
        prior_run = find_latest_run_for(spec.step_id, ctx_hash)
        if prior_run is not None:
            try:
                restored = spec.restore_from_disk(prior_run, ctx)
                if restored is None:
                    # Run partiel / en cours — on ignore silencieusement.
                    pass
                else:
                    st.session_state[f"{spec.step_id}:result"] = (
                        ctx_hash, restored
                    )
                    stored = st.session_state[f"{spec.step_id}:result"]
                    st.toast(
                        f"Résultat précédent restauré depuis "
                        f"`{prior_run.name}`.",
                        icon="♻️",
                    )
            except Exception as e:  # noqa: BLE001
                st.warning(
                    f"Restauration impossible depuis `{prior_run.name}` : {e}"
                )

    # ─── ④ Résultat (invalidé si le contexte a changé) ────────────────────
    if stored and stored[0] == ctx_hash:
        with step_card(4, "Résultat"):
            if spec.render_result is not None:
                spec.render_result(stored[1], ctx)
            else:
                st.info("Résultat calculé (aucun rendu défini).")
    elif stored and stored[0] != ctx_hash:
        st.info(
            "Le résultat précédent est obsolète suite à un changement "
            "d'inputs. Relancez le calcul pour le mettre à jour."
        )
