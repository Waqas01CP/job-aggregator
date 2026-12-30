"""Every Confirmation clause from ADR-0050 on, and what holds it.

ADR-0049, amended 2026-10-03: "Every Confirmation clause in a record is
either a test or explicitly marked as checkable only on live runs. None stays
as prose." ADR-0050's Confirmation said from 2026-09-28 that the closure test
must not fire on a board polled but not read back far enough, nothing
enforced it, and on 2026-10-01 and 10-02 it fired on 47 open rows.

Each clause is keyed by its bold lead, exactly as the record writes it, and
holds one of:
- `tests`: the tests that hold it, as `module.Class.method` under `tests/`;
- `live`: why it can only be seen on live runs or private data;
- `unbuilt`: why there is nothing to test yet.
`gap` adds what a clause claims that nothing holds, reported to the
architecture chat. A paragraph whose lead is "Live only:" declares itself.
`tests/test_fitness.py` checks this file against the records and the suite.
"""

LIVE_ONLY_LEAD = "Live only:"

CONFIRMATIONS = {
    "0050": {
        "The verify step must be seen refusing.": {"tests": [
            "test_sweep.TestStep2StoreVerifyDelete.test_the_verify_refuses_until_the_store_holds_the_row"]},
        "The skip must be seen both ways, and at the member level.": {"tests": [
            "test_projection.TestTheSkip.test_both_ways_against_a_hand_written_store",
            "test_projection.TestTheSkip.test_any_member_in_a_store_skips_the_whole_group",
            "test_projection.TestTheSkipOnARealGroup."
            "test_one_non_representative_member_in_a_store_suppresses_a_whole_speechify_group"]},
        "The skip must be seen reading by reason.": {"tests": [
            "test_projection.TestTheSkip.test_the_removal_store_is_read_by_reason_both_ways"]},
        "The closure test must not fire on a skipped board.": {"tests": [
            "test_closure.TestAbsence.test_four_evening_runs_with_himalayas_skipped_close_nothing",
            "test_sweep.TestSteps4And5Closed.test_four_skipped_evenings_mark_no_himalayas_row"]},
        "The closure test must not fire on a board that was polled but not read back far "
        "enough.": {"tests": [
            "test_closure.TestAbsence.test_a_paginated_run_that_stopped_short_did_not_reach_the_posting",
            "test_closure.TestAbsence.test_a_paginated_run_without_its_reach_recorded_never_counts",
            "test_sweep.TestSteps4And5Closed."
            "test_the_marks_the_pinned_posting_caused_clear_on_the_next_sweep"]},
        "`Closed` must be seen appearing and then retiring.": {"tests": [
            "test_sweep.TestSteps4And5Closed.test_closed_appears_then_retires",
            "test_closure.TestTheConfiguredCount.test_it_closes_on_the_twelfth_polled_run_and_not_the_eleventh"]},
        "A cleared `Status` must be seen removing nothing": {"tests": [
            "test_sweep.TestStep1Copy.test_a_cleared_status_removes_no_copy",
            "test_sweep.TestStep1Copy.test_a_status_changed_away_from_accepted_keeps_its_copy"]},
        "A superseded rejection copy must be seen saved before it goes": {"tests": [
            "test_sweep.TestStep1Copy.test_a_superseded_rejection_copy_is_saved_before_it_goes",
            "test_sweep.TestStep1Copy.test_a_superseded_copy_waits_while_its_record_is_not_on_origin"]},
        "The clock must not move on a projection write.": {"tests": [
            "test_sweep.TestNoClockMoves.test_neither_the_projection_nor_the_sweep_moves_a_clock"]},
        "`accepted` must be seen surviving.": {"tests": [
            "test_sweep.TestStep3RejectionTables.test_accepted_is_deleted_by_no_clock"]},
        "The month's count must be seen crossing the line.": {"tests": [
            "test_run.TestBudgetLine.test_past_sixty_percent_before_the_fifteenth_says_so"]},
    },
    "0051": {
        "The read-back must be seen refusing.": {"tests": [
            "test_private_store.TestTheFullBranch.test_the_read_back_refuses_a_file_the_branch_does_not_hold",
            "test_private_store.TestTheFullBranch.test_the_read_back_refuses_a_file_missing_after_the_push",
            "test_run.TestMain.test_a_failed_full_save_is_retried_by_the_next_run"]},
        "The partial fetch must be exercised against a real one.": {"tests": [
            "test_private_store.TestTheFullBranch.test_a_later_save_never_needs_an_earlier_files_contents"]},
        "On-demand downloads must be refused for the whole save": {"tests": [
            "test_private_store.TestTheFullBranch.test_no_command_of_a_save_may_download_on_demand"]},
        # Described from 2026-09-26 and missing until 2026-10-03, when the
        # operator said build it: `storage.commit_files` refuses it now.
        "The public branch must be seen refusing description text": {"tests": [
            "test_storage.TestDataBranch.test_the_public_branch_refuses_description_text",
            "test_storage.TestDataBranch.test_a_description_field_in_a_run_log_is_refused",
            "test_normalise.TestRowShape.test_no_description_field_exists_on_a_row"]},
        "A `pending: 0` run must write no file at all": {"tests": [
            "test_run.TestMain.test_every_posting_is_saved_whole_to_the_private_full_branch"]},
    },
    "0052": {
        "A posting exactly seven days old at first sight must be admitted, and one a second "
        "older must be dropped.": {"tests": [
            "test_filters.TestTheAgeRule.test_the_boundary_to_the_second_and_a_week_later",
            "test_filters.TestTheAgeRule.test_seven_days_old_at_first_sight_is_kept_and_a_minute_more_is_not"]},
        "An admitted row must still be admitted a week later.": {"tests": [
            "test_filters.TestTheAgeRule.test_the_boundary_to_the_second_and_a_week_later",
            "test_filters.TestTheAgeRule.test_admitted_once_it_stays_however_long_it_waits"]},
        "A Lever posting older than a week must be admitted": {"tests": [
            "test_filters.TestTheAgeRule.test_a_lever_posting_is_never_dropped_for_age"]},
        "Widening the limit must admit what it previously dropped.": {"tests": [
            "test_backfill.TestWideningTheAgeLimit."
            "test_widening_the_limit_admits_what_it_dropped_with_first_seen_intact"]},
        "No drop may be unlogged.": {"tests": [
            "test_filters.TestTheAgeRule.test_an_age_drop_names_both_dates",
            "test_filters.TestChainOrder.test_each_drop_names_exactly_one_rule"]},
    },
    "0053": {
        "The walk must not stop on a pinned posting.": {"tests": [
            "test_himalayas.TestStopRule.test_a_pinned_old_posting_does_not_stop_the_walk"]},
        "A posting browse already stored must not be new to search.": {"tests": [
            "test_himalayas.TestRunIntegration.test_a_posting_browse_stored_is_not_new_to_search"]},
        "The age limit must stop a walk, and must not stop it one posting early.": {"tests": [
            "test_himalayas.TestRunIntegration.test_with_no_mark_the_walk_stops_at_the_age_limit",
            "test_himalayas.TestRunIntegration.test_a_posting_exactly_at_the_age_limit_does_not_end_the_walk"]},
        "The snapshot assumption must be measured as a series, not once.": {
            "live": "a property of the live search endpoint across days; read from production "
                    "run logs, and found false on 2026-09-30"},
        "The agreement check must be seen disagreeing.": {"tests": [
            "test_himalayas.TestRunIntegration.test_the_agreement_check_is_seen_disagreeing"]},
        "The morning walk must be seen reading past the stored mark to the age limit, and the "
        "evening walk stopping at its mark.": {"tests": [
            "test_himalayas.TestRunIntegration.test_the_morning_walk_reads_to_the_feeds_end_and_the_evening_stops_at_its_mark",
            "test_himalayas.TestRunIntegration.test_the_shipped_search_board_walks_deep_on_the_morning_only"]},
        "Pages per morning must be reported for a week": {
            "live": "a count over a week of production mornings; each walk's pages are in its "
                    "run log"},
    },
    "0054": {
        "The pinned settings must be seen failing.": {"tests": [
            "test_workflow.TestWorkflow.test_no_waiting_run_is_ever_cancelled"]},
        "The run count against elapsed time must be readable in one command": {"tests": [
            "test_run_log_report.TestDistribution.test_the_span_is_measured_from_the_runs_not_the_files",
            "test_run_log_report.TestAgainstTheRealWriter.test_a_log_written_by_a_run_is_read_back"]},
    },
    "0055": {
        "A dry run must change nothing": {"tests": [
            "test_clearing.TestTheDryRun.test_a_dry_run_changes_nothing",
            "test_clearing.TestTheConfirmIsBoundToItsDryRun."
            "test_the_dry_runs_list_sits_outside_every_outcome_directory"]},
        "The confirmation must be required.": {"tests": [
            "test_clearing.TestTheConfirmation.test_a_confirmed_run_needs_a_recent_dry_run_of_the_same_request"]},
        "A removed row must not come back.": {"tests": [
            "test_clearing.TestRowsLeave.test_a_removed_row_does_not_come_back"]},
        "A rule-dropped row must still come back": {"tests": [
            "test_projection.TestTheSkip.test_the_removal_store_is_read_by_reason_both_ways",
            "test_projection.TestTheSkip.test_the_clock_and_the_tool_keep_a_row_out"]},
        "`accepted` must be seen surviving the tool.": {"tests": [
            "test_clearing.TestRowsLeave.test_the_tool_never_deletes_from_accepted"]},
        "The clock must be seen firing and not firing.": {"tests": [
            "test_sweep.TestTheClock.test_a_row_29_days_unreviewed_stays",
            "test_sweep.TestTheClock.test_at_31_days_it_is_stored_then_removed_on_a_later_run"]},
        "Every removal must be named in the run log": {"tests": [
            "test_clearing.TestRowsLeave.test_a_removed_row_does_not_come_back",
            "test_sweep.TestTheClock.test_an_aggregator_rows_identity_is_masked_in_the_log"]},
    },
    "0056": {
        "The week's measurement is the first check, and it is the one that decides the build.": {
            "live": "group counts over a clean week of production mornings, due 2026-10-05"},
        "When the delta is built, these must hold, each with a mutation that breaks it.": {
            "unbuilt": "the delta is built only if the week's measurement says so"},
        "The trigger arithmetic must be checkable from the run log alone": {"tests": [
            "test_projection.TestStages.test_each_stage_is_counted",
            "test_run.TestMain.test_a_committing_run_projects_and_logs_what_it_sent"]},
    },
    "0057": {
        "ADR-0041's case set must all be kept": {"tests": [
            "test_filters.TestTheLocationRule.test_karachi_sindh_is_not_dropped",
            "test_filters.TestTheLocationRule.test_karachi_punjab_pakistan_is_not_dropped",
            "test_filters.TestTheLocationRule.test_a_worldwide_remote_posting_is_not_dropped",
            "test_filters.TestTheLocationRule.test_an_absent_location_is_not_dropped"]},
        "A posting naming one open place among closed ones must be kept.": {"tests": [
            "test_filters.TestTheLocationRule.test_one_eligible_place_in_a_list_keeps_it",
            "test_filters.TestTheLocationRule.test_pakistan_anywhere_in_the_list_keeps_it"]},
        "The structured place must never keep a posting the text drops": {"tests": [
            "test_filters.TestTheSourcesOwnPlace."
            "test_a_posting_the_text_drops_is_never_kept_by_the_sources_place",
            "test_filters.TestTheSourcesOwnPlace."
            "test_a_city_the_rule_cannot_place_is_closed_by_the_sources_country"]},
        '"No visa sponsorship" must never drop a posting, and a working-hours time zone must '
        'never drop one.': {"tests": [
            "test_description.TestRequirements.test_no_visa_sponsorship_is_never_a_requirement",
            "test_filters.TestTheLocationRule.test_places_he_can_take_are_kept"]},
        "ADR-0041's corpus check stands as a regression check": {
            "live": "its 91 saved Himalayas postings are aggregator content, which ADR-0020 keeps "
                    "out of this repository, so it runs by hand against the private copy; exact "
                    "on 2026-09-30"},
        "Every drop must name its field and quote the home country from configuration": {"tests": [
            "test_filters.TestTheLocationRule.test_a_drop_names_the_field_and_the_home_country_from_configuration",
            "test_preference_audit.TestTheShippedTree.test_no_module_hard_codes_a_preference",
            "test_preference_audit.TestTheAuditCanFail.test_a_country_in_code_is_a_violation"]},
        "On Hacker News, a post on site or hybrid in a place the rule cannot name must be "
        "dropped, and the same post remote must be kept.": {"tests": [
            "test_filters.TestTheHeaderPlace."
            "test_on_site_in_a_place_it_cannot_name_drops_and_the_same_remote_is_kept",
            "test_filters.TestTheHeaderPlace.test_the_exception_is_hacker_news_alone"]},
    },
    "0058": {
        "No derived value may be anything but a number, a configured place name or a flag.": {
            "tests": ["test_description.TestTheRowKeepsNoWords.test_greenhouse_reads_its_content",
                      "test_description.TestTheRowKeepsNoWords.test_lever_reads_its_sections",
                      "test_description.TestTheRowKeepsNoWords.test_himalayas_reads_its_description",
                      "test_description.TestTheRowKeepsNoWords."
                      "test_a_requirement_naming_no_known_place_is_left_out",
                      "test_storage.TestDataBranch.test_the_public_branch_refuses_description_text"]},
        "The experience rule's edges": {"tests": [
            "test_description.TestYears.test_a_range_counts_by_its_low_end",
            "test_description.TestYears.test_a_figure_glued_to_a_word_is_read",
            "test_description.TestYears.test_a_line_opened_to_fresh_graduates_is_not_a_minimum",
            "test_filters.TestTheExperienceRule.test_the_limit_itself_is_kept",
            "test_filters.TestTheExperienceRule.test_a_figure_over_the_limit_drops_and_says_so",
            "test_filters.TestTheExperienceRule.test_any_figure_over_drops_not_only_the_first"]},
        '"No visa sponsorship" must never set a required place.': {"tests": [
            "test_description.TestRequirements.test_no_visa_sponsorship_is_never_a_requirement"]},
        "A posting with no description must be kept.": {"tests": [
            "test_description.TestLines.test_nothing_to_read",
            "test_filters.TestTheExperienceRule.test_a_description_stating_no_figure_keeps"]},
    },
    "0059": {
        "A source's place must never change the display's order.": {"tests": [
            "test_projection.TestTheRowSent.test_a_sources_place_never_moves_its_order_date"]},
        "One source's check must not touch another's.": {"tests": [
            "test_contract.TestEachSourceOnItsOwn.test_one_check_raising_leaves_the_others_found_and_fetched",
            "test_contract.TestEachSourceOnItsOwn.test_a_failed_check_names_where_it_raised_and_never_its_message",
            "test_contract.TestEachSourceOnItsOwn.test_a_failing_board_cannot_spend_another_platforms_budget",
            "test_contract.TestEachSourceOnItsOwn.test_a_failing_board_cannot_open_another_platforms_breaker",
            "test_contract.TestMain."
            "test_one_platforms_failed_check_commits_the_others_and_exits_2",
            "test_workflow.TestContractWorkflow.test_a_failed_platform_is_pushed_and_then_marked_failed"]},
        "A contract finding must be seen as a row in Airtable": {
            "tests": ["test_health.TestWhatIsARow.test_each_changed_field_is_a_row_and_ours_says_so",
                      "test_health.TestWhatIsARow.test_a_failed_unreachable_or_new_platform_is_one_row",
                      "test_run.TestMain.test_a_failure_reaches_the_health_table_once"],
            "live": "seen as a row in Health test once the operator sets its secret, which the "
                    "seat asked of him on 2026-10-07; the tables exist"},
        "No source is built without its contract check": {"tests": [
            "test_fitness.TestFitnessFunctions.test_every_source_has_its_own_contract_check",
            "test_contract.TestConsumedFields.test_every_platform_the_run_polls_is_checked"]},
    },
    # The read-back, built as `a3e387a` on 2026-10-07; the record landed on
    # 2026-10-09 with no entry here, and every workflow's test step failed
    # until there was one. Four tests added with these entries: the empty
    # upsert, the rule change, the dropped row and the failed read.
    "0060": {
        "A run in which nothing changed sends no upsert call.": {"tests": [
            "test_projection.TestTheReadBack.test_a_display_already_showing_every_row_is_sent_nothing",
            "test_run.TestMain.test_a_run_sends_only_what_jobs_does_not_already_show",
            "test_airtable.TestRequestShape.test_an_empty_upsert_makes_no_call"]},
        "A row whose pipeline-owned field changed is sent, and one whose fields did not is "
        "not.": {"tests": [
            "test_projection.TestTheReadBack.test_a_field_shown_otherwise_is_sent",
            "test_projection.TestTheReadBack.test_each_field_compared_is_one_the_pipeline_owns",
            "test_projection.TestTheReadBack.test_empty_and_omitted_agree_and_whitespace_is_not_a_change"]},
        "A rule change reaches the display": {"tests": [
            "test_projection.TestTheReadBack.test_a_rule_change_resends_the_rows_it_moves_and_only_those",
            "test_projection.TestTheReadBack.test_a_field_shown_otherwise_is_sent"]},
        "A failed read fails the projection.": {"tests": [
            "test_run.TestMain.test_a_failed_read_of_jobs_fails_the_projection"]},
        "A row the current rules no longer admit still leaves the display through the "
        "sweep": {"tests": [
            "test_projection.TestTheReadBack.test_a_row_the_rules_now_drop_is_left_to_the_sweep",
            "test_airtable.TestNoReadPath.test_the_only_public_verb_is_upsert",
            "test_sweep.TestStep6Removed."
            "test_a_row_a_rule_now_drops_is_stored_with_the_rule_then_removed"]},
    },
    # The isolation, `2c38f6f` on 2026-10-04, and the Health table, `9a23387`
    # on 2026-10-07. Every lead was already held; the record landed on
    # 2026-10-09 with no entry here.
    "0061": {
        "A finding must not fail the run, and a crash must not produce a finding.": {"tests": [
            "test_contract.TestMain.test_a_renamed_field_exits_0_both_times_and_is_named_with_both_shapes",
            "test_contract.TestMain.test_a_crash_exits_1_and_commits_no_log"]},
        "One platform's failure must not touch another's check.": {"tests": [
            "test_contract.TestEachSourceOnItsOwn.test_one_check_raising_leaves_the_others_found_and_fetched",
            "test_contract.TestEachSourceOnItsOwn.test_a_failed_check_names_where_it_raised_and_never_its_message",
            "test_contract.TestEachSourceOnItsOwn.test_a_failing_board_cannot_spend_another_platforms_budget",
            "test_contract.TestEachSourceOnItsOwn.test_a_failing_board_cannot_open_another_platforms_breaker",
            "test_contract.TestMain."
            "test_one_platforms_failed_check_commits_the_others_and_exits_2",
            "test_workflow.TestContractWorkflow.test_a_failed_platform_is_pushed_and_then_marked_failed"]},
        "A failed check's detail must never carry the exception's message.": {"tests": [
            "test_contract.TestEachSourceOnItsOwn.test_a_failed_check_names_where_it_raised_and_never_its_message"]},
        "An event must become one `Health` row, and only once": {"tests": [
            "test_health.TestWhatIsARow.test_a_healthy_check_and_a_healthy_run_are_no_rows",
            "test_health.TestWhatIsARow.test_each_changed_field_is_a_row_and_ours_says_so",
            "test_health.TestWhatIsARow.test_a_failed_unreachable_or_new_platform_is_one_row",
            "test_health.TestWhatIsARow.test_every_failing_part_of_a_run_is_a_row",
            "test_health.TestSentOnce.test_an_event_recorded_as_sent_is_not_sent_again",
            "test_health.TestSentOnce.test_contract_findings_are_pending_too_and_each_key_once",
            "test_run.TestMain.test_a_failure_reaches_the_health_table_once"]},
    },
}

# ADR-0063 supersedes ADR-0059 (2026-10-18): its four leads word for word, held
# by the same tests, and three new ones, unbuilt until Brief 16 builds them.
# ADR-0059's own entries stay, since every record from ADR-0050 on is read.
CONFIRMATIONS["0063"] = dict(CONFIRMATIONS["0059"], **{
    "Every run log must name the commit that ran it.": {"tests": [
        "test_run.TestTheRunLogsCommit.test_on_the_workflow_it_is_the_workflows_commit",
        "test_run.TestTheRunLogsCommit.test_elsewhere_it_is_the_checkouts_own",
        "test_contract.TestCheck.test_the_check_names_the_commit_that_ran_it"]},
    "A source built while the allowance cannot carry its rows must be seen fetching and "
    "storing, and sending nothing to Airtable.": {"tests": [
        "test_projection.TestHeldSources.test_a_held_sources_rows_are_counted_and_none_is_sent",
        "test_run.TestHackerNewsInTheRun.test_the_thread_is_found_then_read_and_stored_privately",
        "test_run.TestTheCeiling."
        "test_the_sources_held_name_sources_this_build_adapts_and_ship_empty"]},
    "Every second-wave posting must be seen linking to its source's own page and naming "
    "its source.": {"tests": [
        "test_adapters.TestHackerNews.test_the_link_is_the_posts_own_page_on_hacker_news",
        "test_adapters.TestHnJobs.test_the_link_is_the_storys_own_page_and_no_text_is_none",
        "test_adapters.TestJobicy.test_the_link_is_jobicys_own_page_and_jobicy_the_source",
        "test_adapters.TestRemoteOK.test_the_link_is_its_remote_ok_page_and_remote_ok_the_source",
        "test_adapters.TestWeWorkRemotely."
        "test_the_link_is_its_page_on_we_work_remotely_and_it_the_source",
        "test_adapters.TestPythonOrg.test_the_link_is_its_page_on_python_org_and_it_the_source",
        "test_adapters.TestHasjob.test_the_link_is_its_page_on_hasjob_and_it_the_source",
        "test_adapters.TestStartupJobs."
        "test_the_link_is_its_page_on_startup_jobs_and_it_the_source"]},
})

# ADR-0062 consolidates ADR-0050 (2026-10-16): its eleven leads word for word,
# held by the same tests, and six new ones, held since its build (Brief 13,
# item 1). ADR-0050's own entries stay, since every record from ADR-0050 on
# is read.
CONFIRMATIONS["0062"] = dict(CONFIRMATIONS["0050"], **{
    "`gone` must be seen keeping a posting out for good": {"tests": [
        "test_sweep.TestGone.test_gone_keeps_a_posting_out_for_good",
        "test_sweep.TestGone.test_a_gone_row_waits_while_its_record_is_not_on_origin",
        "test_sweep.TestGone.test_gone_on_an_accepted_posting_keeps_its_copy",
        "test_sweep.TestGone.test_a_gone_mark_supersedes_a_rejection_copy_as_any_status_change"]},
    "`applied` must be seen making the copy with its `Stage` in one sweep": {"tests": [
        "test_sweep.TestApplied.test_applied_makes_the_copy_with_its_stage_in_one_sweep",
        "test_sweep.TestApplied.test_applied_raises_a_stage_and_never_lowers_or_overwrites_one",
        "test_sweep.TestApplied.test_an_applied_row_is_stored_as_accepted_with_applied_in_its_record",
        "test_airtable_sweep.TestOnlyWhatThePipelineOwns."
        "test_a_transcription_sends_one_field_and_stage_only_as_applied",
        "test_clearing.TestRowsLeave."
        "test_an_applied_row_is_cleared_as_accepted_and_a_gone_row_is_already_leaving"]},
    "A `Reason` must be seen reaching the copy and the store": {"tests": [
        "test_sweep.TestReason.test_a_reason_reaches_the_copy_and_the_store",
        "test_sweep.TestReason.test_a_reason_outside_the_fields_choices_is_kept_and_named",
        "test_sweep.TestReason."
        "test_a_reason_he_set_on_a_copy_is_never_overwritten_and_an_empty_one_is_filled",
        "test_airtable_sweep.TestOnlyWhatThePipelineOwns."
        "test_a_copy_carrying_status_or_another_tables_field_is_refused",
        "test_fitness.TestFitnessFunctions.test_every_writer_sends_only_what_the_pipeline_owns"]},
    "A `Status` the sweep does not know must make no copy and move no clock.": {"tests": [
        "test_sweep.TestUnknownStatusAndTheNumber."
        "test_a_status_the_sweep_does_not_know_makes_no_copy_and_moves_no_clock"]},
    "`Jobs No.` must be seen following the posting into `accepted`.": {"tests": [
        "test_sweep.TestUnknownStatusAndTheNumber.test_the_jobs_number_follows_the_posting_into_accepted",
        "test_airtable_sweep.TestOnlyWhatThePipelineOwns."
        "test_a_copy_may_carry_its_own_tables_transcribed_field"]},
    "The ceiling must be seen refusing at the configured figure": {"tests": [
        "test_run.TestTheCeiling.test_the_shipped_ceiling_reaches_every_client_the_run_builds",
        "test_run.TestTheCeiling.test_at_the_ceiling_the_display_stops_and_the_fetch_is_stored",
        "test_run.TestTheCeiling.test_a_ceiling_above_the_allowance_is_refused"]},
})

# ADR-0064 supersedes ADR-0058 (2026-12-22): three leads word for word, held by
# the same tests; the first widened to labels from a configured list, as
# ADR-0058's own annotation of 2026-10-19 allowed, and held by the label tests
# beside its own; and two new. The agency order is held since `62bc45d`; the
# two requirement wordings since Brief 22's item 4.
# ADR-0058's own entries stay, since every record from ADR-0050 on is read.
CONFIRMATIONS["0064"] = {
    "No derived value may be anything but a number, a configured place name, a flag or a "
    "label from a configured list.": {"tests": CONFIRMATIONS["0058"][
        "No derived value may be anything but a number, a configured place name or a flag."]["tests"]
        + ["test_description.TestWhoReads.test_the_labels_are_the_closed_list_in_their_order",
           "test_description.TestTheRowKeepsNoWords."
           "test_who_reads_keeps_the_label_and_never_the_name_or_the_address"]},
    "The experience rule's edges": CONFIRMATIONS["0058"]["The experience rule's edges"],
    '"No visa sponsorship" must never set a required place.':
        CONFIRMATIONS["0058"]['"No visa sponsorship" must never set a required place.'],
    "Each of the two requirement wordings of 2026-12-22 must set its place.": {"tests": [
        "test_description.TestRequirements.test_the_two_wordings_of_2026_12_22_name_their_place",
        "test_description.TestRequirements.test_working_in_person_names_no_place"]},
    "A posting with no description must be kept.":
        CONFIRMATIONS["0058"]["A posting with no description must be kept."],
    "An agency writing for a client must be labelled an agency, whoever writes for it, and a "
    "founder naming a recruiter must stay a founder.": {"tests": [
        "test_description.TestWhoReads.test_an_agencys_own_founder_or_engineer_reads_as_the_agency",
        "test_description.TestWhoReads."
        "test_a_posting_saying_several_things_is_labelled_by_the_first_in_order"]},
}

# ADR-0065 (2026-12-25), held since Brief 24's item 1 by `src/measure.py`,
# the part of the filter measure the suite holds.
CONFIRMATIONS["0065"] = {
    # Reworded 2026-12-26 (ADR-0065's Changes) from "A posting the rules of its
    # day should have dropped must count as poor filtering in the measure, and
    # one within every rule must not.", which the field-mark test contradicted;
    # and 2026-12-29 from "... unless that mark names a rule the posting
    # passes.", which read literally took every rule miss out of the measure.
    "A posting the rules of its day drop must count as poor filtering in the measure; one "
    "within every rule keeps his mark, unless that mark names a rule whose line the posting "
    "is within by what that rule read.": {"tests": [
        "test_measure.TestAMarkUnderTheRules."
        "test_a_posting_past_its_readers_limit_is_poor_filtering_one_within_it_is_not",
        "test_measure.TestAMarkUnderTheRules."
        "test_an_experience_mark_within_the_line_of_the_day_leaves_the_measure",
        "test_measure.TestAMarkUnderTheRules.test_outside_his_field_and_a_sub_domain_keep_his_marks",
        "test_measure.TestAMarkUnderTheRules.test_a_duplicate_is_a_line_of_its_own"]},
    "A measure must never rewrite a mark.": {"tests": [
        "test_measure.TestTheMeasureOnlyReads.test_it_reads_the_stores_and_rewrites_no_mark"]},
}

# ADR-0066 (2026-12-25), held since Brief 24's item 3. The first clause's run
# over the real stores is its "Live only:" paragraph's, reported before each
# addition is switched on.
CONFIRMATIONS["0066"] = {
    # Reworded 2026-12-26 (ADR-0066's Changes, Mercor's exception) from "An
    # employer on the vendor list or the excluded-employer list must have no
    # posting among his accepted or applied rows."
    "An employer on the vendor list or the excluded-employer list must have no posting among "
    "his accepted or applied rows, unless his decision to list it with that evidence before "
    "him is recorded.": {"tests": [
        "test_filters.TestTheEmployerLists."
        "test_a_listed_employer_has_no_posting_among_his_accepted_or_applied_rows",
        "test_filters.TestTheEmployerLists.test_a_recorded_exception_passes_only_the_postings_before_him",
        "test_filters.TestTheEmployerLists.test_an_exception_needs_its_titles_words_and_date",
        "test_filters.TestTheEmployerLists.test_ewor_is_excluded_by_its_own_list_and_nodeworthy_is_not",
        "test_filters.TestAnnotationVendorFile."
        "test_invisible_technologies_drops_by_title_not_by_employer"]},
    "A title-level drop must match only its own employer's postings:": {"tests": [
        "test_filters.TestTheEmployerLists.test_a_title_level_drop_matches_only_its_own_employer",
        "test_filters.TestTheEmployerLists.test_a_keep_word_keeps_a_listed_employers_title"]},
}
