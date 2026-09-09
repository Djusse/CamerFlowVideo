import { useNavigate, useParams } from 'react-router-dom';
import { useState } from 'react';
import Sidebar from '../components/dashboard/Sidebar';
import PipelineMonitor from '../components/pipeline/PipelineMonitor';

const PipelineMonitorPage = () => {
    const { batchId } = useParams<{ batchId: string }>();
    const navigate = useNavigate();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    if (!batchId) {
        navigate('/dashboard', { replace: true });
        return null;
    }

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            <main className={`flex-1 p-4 sm:p-8 transition-all duration-300 ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-6xl mx-auto">
                    <PipelineMonitor batchId={batchId} />
                </div>
            </main>
        </div>
    );
};

export default PipelineMonitorPage;