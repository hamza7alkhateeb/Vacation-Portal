import { Link, useNavigate, useParams } from 'react-router-dom'
import { leavesApi } from '../api.js'
import RequestForm from '../components/RequestForm.jsx'
import { ErrorAlert, PageHeader, Panel, Spinner } from '../components/ui.jsx'
import { useAsync } from '../hooks/useAsync.js'

// /requests/new and /requests/:id/edit (own Drafts only, BR-42).
export default function RequestFormPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { data, error, loading } = useAsync(
    () => Promise.all([leavesApi.types(), id ? leavesApi.getRequest(id) : Promise.resolve(null)]),
    [id],
  )

  if (loading) return <Spinner />
  if (error) return <ErrorAlert error={error} />

  const [types, existing] = data
  const editable = !existing || existing.allowed_actions.includes('edit')

  return (
    <div className="row justify-content-center">
      <div className="col-lg-8 col-xl-7">
        <PageHeader title={existing ? 'Edit draft' : 'Request a Leave'} />
        {editable ? (
          <Panel title="Leave details">
            <div className="app-tile p-4">
              <RequestForm
                types={types}
                initial={existing ?? undefined}
                onSaved={(saved) => navigate(`/requests/${saved.id}`, { replace: true })}
                onCancel={() => navigate(-1)}
              />
            </div>
          </Panel>
        ) : (
          <div className="alert alert-warning">
            Only drafts can be edited. To change a pending or approved request, cancel it and create a new one.{' '}
            <Link to={`/requests/${existing.id}`}>Back to the request</Link>
          </div>
        )}
      </div>
    </div>
  )
}
