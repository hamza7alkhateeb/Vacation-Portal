import { Link } from 'react-router-dom'
import { leavesApi, PAGE_SIZE } from '../api.js'
import RequestTable from '../components/RequestTable.jsx'
import StatusFilter from '../components/StatusFilter.jsx'
import { ErrorAlert, PageHeader, Pagination, Panel, Spinner } from '../components/ui.jsx'
import { useAsync } from '../hooks/useAsync.js'
import { useListParams } from '../hooks/useListParams.js'

export default function MyRequestsPage() {
  const { status, page, setStatus, setPage } = useListParams()
  const { data, error, loading, reload } = useAsync(
    () => leavesApi.listRequests({ scope: 'mine', status, page }),
    [status, page],
  )

  function handleChanged() {
    // Deleting the last row of a page would leave an empty page; step back.
    if (data?.results.length === 1 && page > 1) setPage(page - 1)
    else reload()
  }

  return (
    <>
      <PageHeader
        title="My requests"
        actions={
          <Link to="/requests/new" className="btn btn-primary">
            <i className="bi bi-plus-lg me-1" aria-hidden="true" />
            Request a Leave
          </Link>
        }
      />

      <Panel title={data ? `Requests (${data.count})` : 'Requests'}>
        <StatusFilter value={status} onChange={setStatus} />
        <ErrorAlert error={error} />
        {loading && !data ? (
          <Spinner />
        ) : (
          data && (
            <div className="app-tile">
              <RequestTable
                requests={data.results}
                onChanged={handleChanged}
                emptyText={status ? 'No requests with this status.' : 'You have no leave requests yet.'}
              />
              <Pagination page={page} pageSize={PAGE_SIZE} count={data.count} onChange={setPage} />
            </div>
          )
        )}
      </Panel>
    </>
  )
}
