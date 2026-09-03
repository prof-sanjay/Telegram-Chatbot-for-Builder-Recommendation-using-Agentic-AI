import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Sidebar from '@/components/layout/Sidebar'
import ChatPage from '@/pages/ChatPage'
import PropertiesPage from '@/pages/PropertiesPage'
import PropertyDetailPage from '@/pages/PropertyDetailPage'
import MarketPage from '@/pages/MarketPage'
import CalculatorPage from '@/pages/CalculatorPage'
import ArchitecturePage from '@/pages/ArchitecturePage'
import NotFoundPage from '@/pages/NotFoundPage'

export default function App() {
  return (
    <BrowserRouter>
      <div className="flex h-screen overflow-hidden bg-slate-50">
        <Sidebar />
        <main className="flex-1 overflow-hidden">
          <Routes>
            <Route path="/"                    element={<Navigate to="/chat" replace />} />
            <Route path="/chat"                element={<ChatPage />} />
            <Route path="/properties"          element={<PropertiesPage />} />
            <Route path="/properties/:id"      element={<PropertyDetailPage />} />
            <Route path="/market"              element={<MarketPage />} />
            <Route path="/calculator"          element={<CalculatorPage />} />
            <Route path="/architecture"        element={<ArchitecturePage />} />
            <Route path="*"                    element={<NotFoundPage />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  )
}
