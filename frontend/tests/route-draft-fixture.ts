type Json = Record<string, unknown>;

export function storeAddressCandidates(call: Json, result: Json) {
  call.context_revision = result.context_revision;
  const state = call.state_snapshot as Json;
  const slot = result.slot === 'PICKUP' ? 'pickup' : 'dropoff';
  (state.candidate_sets as Json)[slot] = {
    candidate_set_id: result.candidate_set_id, expires_at: result.expires_at, candidates: result.candidates,
  };
}

export function applyRouteDraft(call: Json, command: Json | null) {
  if (command?.expected_context_revision !== call.context_revision) throw new Error('Stale route draft fixture');
  const state = call.state_snapshot as Json;
  const slot = command?.slot === 'PICKUP' ? 'pickup' : 'dropoff';
  const sets = state.candidate_sets as Record<string, { candidates: Json[] } | null>;
  if (command?.clear === true) {
    if ((state.route as Json)[slot] || sets[slot]) call.context_revision = Number(call.context_revision) + 1;
    sets[slot] = null;
    state.route = { ...(state.route as Json), [slot]: null, confirmed: false, confirmed_context_revision: null };
    state.current_quote_id = null;
    state.current_confirmation_request_id = null;
    return { call_session_id: call.call_session_id, context_revision: call.context_revision };
  }
  const candidates = sets[slot];
  const selected = candidates?.candidates.find((item) => item.candidate_id === command?.candidate_id);
  if (!candidates || !selected) throw new Error('Missing route draft fixture candidate');
  state.route = { ...(state.route as Json), [slot]: selected.address, confirmed: false, confirmed_context_revision: null };
  call.context_revision = Number(call.context_revision) + 1;
  return { call_session_id: call.call_session_id, context_revision: call.context_revision };
}
