import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'

const linkCls = ({ isActive }: { isActive: boolean }) =>
  `block px-3 py-2 rounded-lg text-sm font-medium ${isActive ? 'bg-indigo-100 text-indigo-700' : 'text-slate-600 hover:bg-slate-100'}`

export default function AdminLayout() {
  const { user, logout } = useAuth()
  return (
    <div className="min-h-screen flex">
      <aside className="w-60 border-r bg-white p-4 flex flex-col gap-1">
        <div className="px-3 py-3 mb-2">
          <div className="font-semibold text-indigo-700">VerifyFlow</div>
          <div className="text-xs text-slate-500">{user?.organization_name}</div>
        </div>
        <NavLink to="/" end className={linkCls}>Dashboard</NavLink>
        <NavLink to="/verifications" className={linkCls}>Verifications</NavLink>
        <NavLink to="/verifications/new" className={linkCls}>New verification</NavLink>
        <NavLink to="/flows" className={linkCls}>Flows</NavLink>
        <NavLink to="/api-keys" className={linkCls}>API keys</NavLink>
        <NavLink to="/webhooks" className={linkCls}>Webhooks</NavLink>
        <div className="mt-auto pt-4 border-t">
          <div className="px-3 py-2 text-xs text-slate-500 truncate">{user?.email}</div>
          <button onClick={logout} className="w-full text-left px-3 py-2 text-sm text-rose-600 hover:bg-rose-50 rounded-lg">Logout</button>
        </div>
      </aside>
      <main className="flex-1 p-8 overflow-auto"><Outlet /></main>
    </div>
  )
}
