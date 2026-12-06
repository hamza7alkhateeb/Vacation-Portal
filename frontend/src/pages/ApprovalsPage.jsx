import { leavesApi, PAGE_SIZE } from '../api.js'
import RequestTable from '../components/RequestTable.jsx'
import StatusFilter from '../components/StatusFilter.jsx'
import { ErrorAlert, PageHeader, Pagination, Panel, Spinner } from '../components/ui.jsx'
import { useAsync } from '../hooks/useAsync.js'
import { useListParams } from '../hooks/useListParams.js'
import { useAuth } from '../auth/AuthContext.js'

// Manager: own team's requests. HR Admin: everyone's. Enforced by the API (§2, BR-05);
// requests the user can't decide (e.g. their own, BR-03) come without approve/reject.
export default function ApprovalsPage() {
  const { user } = useAuth()
  const { status, page, setStatus, setPage } = useListParams('PENDING')
  const { data, error, loading, reload } = useAsync(
    () => leavesApi.listRequests({ scope: 'team', status, page }),
    [status, page],
  )

  function handleChanged() {
    if (status === 'PENDING' && data?.results.length === 1 && page > 1) setPage(page - 1)
    else reload()
  }

  return (
    <>
      <PageHeader
        title="Approvals"
        subtitle={user.role === 'HR_ADMIN' ? 'Leave requests from all employees.' : 'Leave requests from your team.'}
      />

      <Panel title={data ? `Team requests (${data.count})` : 'Team requests'}>
        <StatusFilter
          value={status}
          onChange={setStatus}
          statuses={['PENDING', 'APPROVED', 'REJECTED', 'CANCELLED']}
        />
        <ErrorAlert error={error} />
        {loading && !data ? (
          <Spinner />
        ) : (
          data && (
            <div className="app-tile">
              <RequestTable
                requests={data.results}
                showOwner
                actions={['approve', 'reject']}
                onChanged={handleChanged}
                emptyText={status === 'PENDING' ? 'Nothing waiting for approval.' : 'No requests.'}
              />
              <Pagination page={page} pageSize={PAGE_SIZE} count={data.count} onChange={setPage} />
            </div>
          )
        )}
      </Panel>
    </>
  )
}
