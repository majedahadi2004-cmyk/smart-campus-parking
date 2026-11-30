import { supabase } from '../supabaseClient.js'

const BUCKET = 'gate-photos'

// Short-lived links to review photos, keyed by photo path. The bucket is private.
export async function photoLinks(paths) {
  const wanted = [...new Set(paths.filter(Boolean))]
  if (!wanted.length) return {}
  const { data, error } = await supabase.storage.from(BUCKET).createSignedUrls(wanted, 600)
  if (error) return {}
  return Object.fromEntries((data || []).filter((item) => item.signedUrl).map((item) => [item.path, item.signedUrl]))
}

// Admins only: deletes gate checks, their reviews and their photos. Cannot be undone.
// Photos go first, through the Storage API (Supabase does not allow deleting them from SQL).
export async function deleteGateChecks(events) {
  const paths = events.map((event) => event.photo_path).filter(Boolean)
  if (paths.length) {
    const { error } = await supabase.storage.from(BUCKET).remove(paths)
    if (error) return { error: `Could not delete the photos: ${error.message}` }
  }
  const { data, error } = await supabase.rpc('delete_gate_events', { event_ids: events.map((event) => event.id) })
  if (error) {
    return { error: error.code === 'PGRST202' ? 'Deleting needs a database update (review_photos_and_delete.sql).' : error.message }
  }
  return { deleted: data ?? 0 }
}
