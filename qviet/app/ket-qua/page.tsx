"use client";

import React, { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Download } from 'lucide-react';
import { Button } from '@/components/ui/button';

export default function KetQuaPage() {
    const [data, setData] = useState<any[]>([]);
    const [clusters, setClusters] = useState<any[]>([]);
    const [strategies, setStrategies] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [savingStrategy, setSavingStrategy] = useState<string | null>(null);
    const [activeTab, setActiveTab] = useState<'customers' | 'clusters' | 'strategies'>('customers');

    const handleStrategyChange = (id: string, field: 'shortterm' | 'longterm', value: string) => {
        setStrategies(prev => prev.map(s => s.id === id ? { ...s, [field]: value } : s));
    };

    const handleStrategySave = async (id: string) => {
        setSavingStrategy(id);
        const strat = strategies.find(s => s.id === id);
        if (!strat) return;
        try {
            const res = await fetch('http://localhost:8000/api/strategy/update', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ clusterId: strat.id, shortterm: strat.shortterm, longterm: strat.longterm })
            });
            if (res.ok) {
                // optionally show success flash
            } else {
                alert('Lưu thất bại!');
            }
        } catch (err) {
            console.error(err);
            alert('Có lỗi xảy ra khi lưu!');
        } finally {
            setSavingStrategy(null);
        }
    };

    useEffect(() => {
        fetch('http://localhost:8000/api/results')
            .then(res => res.json())
            .then(res => {
                setData(res.data || []);
                setClusters(res.clusters || []);
                setStrategies(res.strategies || []);
                setLoading(false);
            })
            .catch(err => {
                console.error(err);
                setLoading(false);
            });
    }, []);

    if (loading) {
        return <div className="p-8 text-center text-slate-500 dark:text-[#22c55e]">Đang tải dữ liệu kết quả phân cụm...</div>;
    }

    return (
        <div className="p-8 space-y-8 bg-gradient-to-br from-fuchsia-100 via-purple-100 to-indigo-100 dark:from-[#0a0a0a] dark:via-[#111111] dark:to-[#0a0a0a] min-h-screen font-sans">
            <div className="flex justify-between items-center bg-white dark:bg-[#121212]/70 dark:bg-[#121212]/80 backdrop-blur-xl p-5 rounded-3xl shadow-2xl shadow-purple-300/30 border border-white dark:border-[#2a2a2a]">
                <div className="flex space-x-3 bg-white dark:bg-[#121212]/50 dark:bg-[#1a1a1a]/70 p-2 rounded-2xl shadow-inner border border-purple-50">
                    <button 
                        onClick={() => setActiveTab('customers')}
                        className={`px-5 py-2.5 font-bold text-sm text-center rounded-xl transition-all duration-300 ${activeTab === 'customers' ? 'bg-gradient-to-r from-purple-600 to-indigo-600 text-white shadow-lg shadow-purple-500/40 scale-105' : 'text-purple-700 dark:text-[#4ade80] hover:bg-white dark:bg-[#121212] dark:hover:bg-[#222] hover:text-purple-900 dark:text-[#4ade80] hover:shadow-sm'}`}
                    >
                        Danh sách phân cụm
                    </button>
                    <button 
                        onClick={() => setActiveTab('clusters')}
                        className={`px-5 py-2.5 font-bold text-sm text-center rounded-xl transition-all duration-300 ${activeTab === 'clusters' ? 'bg-gradient-to-r from-purple-600 to-indigo-600 text-white shadow-lg shadow-purple-500/40 scale-105' : 'text-purple-700 dark:text-[#4ade80] hover:bg-white dark:bg-[#121212] dark:hover:bg-[#222] hover:text-purple-900 dark:text-[#4ade80] hover:shadow-sm'}`}
                    >
                        Tất cả các cụm
                    </button>
                    <button 
                        onClick={() => setActiveTab('strategies')}
                        className={`px-5 py-2.5 font-bold text-sm text-center rounded-xl transition-all duration-300 ${activeTab === 'strategies' ? 'bg-gradient-to-r from-purple-600 to-indigo-600 text-white shadow-lg shadow-purple-500/40 scale-105' : 'text-purple-700 dark:text-[#4ade80] hover:bg-white dark:bg-[#121212] dark:hover:bg-[#222] hover:text-purple-900 dark:text-[#4ade80] hover:shadow-sm'}`}
                    >
                        Chiến lược kinh doanh
                    </button>
                </div>
                <div className="flex gap-4">
                    <Button onClick={() => window.location.href = 'http://localhost:8000/api/export/csv'} className="bg-white dark:bg-[#121212]/80 dark:bg-[#121212]/90 border-2 border-fuchsia-300 dark:border-[#333] text-fuchsia-700 hover:bg-fuchsia-50 hover:border-fuchsia-400 flex items-center shadow-md transition-all duration-300 rounded-xl px-5 font-bold group">
                        <Download className="w-5 h-5 mr-2 group-hover:animate-bounce" />
                        Tải CSV Chiến Lược
                    </Button>
                    <Button onClick={() => window.location.href = 'http://localhost:8000/api/export'} className="bg-gradient-to-r from-fuchsia-500 to-purple-600 hover:from-fuchsia-400 hover:to-purple-500 text-white flex items-center shadow-xl shadow-fuchsia-500/40 transition-all duration-300 rounded-xl px-5 font-bold scale-105 hover:scale-110">
                        <Download className="w-5 h-5 mr-2" />
                        Xuất Toàn Bộ
                    </Button>
                </div>
            </div>

            <Card className="border-4 border-white dark:border-[#2a2a2a] shadow-2xl shadow-indigo-200/50 rounded-3xl overflow-hidden bg-white dark:bg-[#121212]/80 dark:bg-[#121212]/90 backdrop-blur-xl">
                <CardContent className="p-0">
                    {activeTab === 'customers' && (
                        <div className="overflow-x-auto">
                            <Table>
                                <TableHeader>
                                    <TableRow className="bg-purple-50/60 dark:bg-[#1a1a1a] border-b-purple-100">
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80]">Mã khách hàng</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80] whitespace-nowrap">Tổng SL hàng</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80] whitespace-nowrap">Tổng giá trị</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80]">Số hóa đơn</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80] whitespace-nowrap">Tần suất</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80] whitespace-nowrap">Ngày mua cuối</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80]">Cụm khách hàng</TableHead>
                                    </TableRow>
                                </TableHeader>
                                <TableBody>
                                    {data.map((row) => (
                                        <TableRow key={row.customerId} className="hover:bg-slate-50/50 dark:hover:bg-[#1e1e1e]">
                                            <TableCell className="font-medium text-slate-900 dark:text-[#22c55e]">{row.customerId}</TableCell>
                                            <TableCell>{row.totalQuantity}</TableCell>
                                            <TableCell>{row.totalPrice}</TableCell>
                                            <TableCell>{row.numInvoices}</TableCell>
                                            <TableCell>{row.frequency}</TableCell>
                                            <TableCell>{row.recency}</TableCell>
                                            <TableCell>
                                                <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold bg-purple-50 dark:bg-[#161616] text-purple-700 dark:text-[#4ade80] border border-purple-100 dark:border-[#2a2a2a]">
                                                    {row.clusterName}
                                                </span>
                                            </TableCell>
                                        </TableRow>
                                    ))}
                                    {data.length === 0 && (
                                        <TableRow>
                                            <TableCell colSpan={7} className="text-center py-10 text-slate-500 dark:text-[#22c55e]">
                                                Chưa có dữ liệu phân cụm
                                            </TableCell>
                                        </TableRow>
                                    )}
                                </TableBody>
                            </Table>
                        </div>
                    )}

                    {activeTab === 'clusters' && (
                        <div className="overflow-x-auto">
                            <Table>
                                <TableHeader>
                                    <TableRow className="bg-purple-50/60 dark:bg-[#1a1a1a] border-b-purple-100">
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80] w-24">Cụm</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80] w-[250px]">Tên cụm</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80]">Mô tả cụm</TableHead>
                                    </TableRow>
                                </TableHeader>
                                <TableBody>
                                    {clusters.map((cluster) => (
                                        <TableRow key={cluster.id} className="hover:bg-slate-50/50 dark:hover:bg-[#1e1e1e]">
                                            <TableCell className="font-semibold text-slate-900 dark:text-[#22c55e]">
                                                <span className="bg-slate-100 dark:bg-[#1a1a1a] text-slate-600 dark:text-[#22c55e] px-2 py-1 flex items-center justify-center rounded-md w-8 h-8">
                                                    {cluster.id}
                                                </span>
                                            </TableCell>
                                            <TableCell>
                                                <span className="inline-flex items-center px-3 py-1 rounded-full text-sm font-semibold bg-purple-50 dark:bg-[#161616] text-purple-700 dark:text-[#4ade80] border border-purple-100 dark:border-[#2a2a2a]">
                                                    {cluster.name}
                                                </span>
                                            </TableCell>
                                            <TableCell className="text-sm text-slate-600 dark:text-[#22c55e] leading-relaxed max-w-xl">
                                                {cluster.description}
                                            </TableCell>
                                        </TableRow>
                                    ))}
                                    {clusters.length === 0 && (
                                        <TableRow>
                                            <TableCell colSpan={3} className="text-center py-10 text-slate-500 dark:text-[#22c55e]">
                                                Chưa có dữ liệu cụm chi tiết
                                            </TableCell>
                                        </TableRow>
                                    )}
                                </TableBody>
                            </Table>
                        </div>
                    )}

                    {activeTab === 'strategies' && (
                        <div className="overflow-x-auto">
                            <Table>
                                <TableHeader>
                                    <TableRow className="bg-purple-50/60 dark:bg-[#1a1a1a] border-b-purple-100">
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80] w-24">Cụm</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80] w-[200px]">Tên cụm</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80] min-w-[280px]">Chiến lược ngắn hạn (1-3 tháng)</TableHead>
                                        <TableHead className="py-4 font-semibold text-purple-900 dark:text-[#4ade80] min-w-[280px]">Chiến lược dài hạn (6-12 tháng)</TableHead>
                                    </TableRow>
                                </TableHeader>
                                <TableBody>
                                    {strategies.map((strat) => (
                                        <TableRow key={strat.id} className="hover:bg-slate-50/50 dark:hover:bg-[#1e1e1e]">
                                            <TableCell className="font-semibold text-slate-900 dark:text-[#22c55e]">
                                                <span className="bg-slate-100 dark:bg-[#1a1a1a] text-slate-600 dark:text-[#22c55e] px-2 py-1 flex items-center justify-center rounded-md w-8 h-8">
                                                    {strat.id}
                                                </span>
                                            </TableCell>
                                            <TableCell>
                                                <span className="inline-flex items-center px-3 py-1 rounded-full text-sm font-bold bg-gradient-to-r from-purple-100 to-fuchsia-100 dark:from-[#1a1a1a] dark:to-[#222] text-purple-700 dark:text-[#4ade80] border border-purple-200 dark:border-[#333] shadow-sm whitespace-nowrap">
                                                    {strat.name}
                                                </span>
                                            </TableCell>
                                            <TableCell className="text-sm text-slate-600 dark:text-[#22c55e] align-top">
                                                <textarea 
                                                    className="w-full min-h-[140px] p-3 bg-purple-50/30 dark:bg-[#161616] border border-purple-100 dark:border-[#2a2a2a] rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-400 focus:border-transparent focus:bg-white dark:focus:bg-[#1a1a1a] transition-all duration-300 resize-y leading-relaxed"
                                                    value={strat.shortterm}
                                                    onChange={(e) => handleStrategyChange(strat.id, 'shortterm', e.target.value)}
                                                />
                                            </TableCell>
                                            <TableCell className="text-sm text-slate-600 dark:text-[#22c55e] align-top relative">
                                                <textarea 
                                                    className="w-full min-h-[140px] p-3 bg-purple-50/30 dark:bg-[#161616] border border-purple-100 dark:border-[#2a2a2a] rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-400 focus:border-transparent focus:bg-white dark:focus:bg-[#1a1a1a] transition-all duration-300 resize-y leading-relaxed"
                                                    value={strat.longterm}
                                                    onChange={(e) => handleStrategyChange(strat.id, 'longterm', e.target.value)}
                                                />
                                                <div className="absolute bottom-4 right-6 flex gap-2">
                                                    <Button 
                                                        size="sm" 
                                                        onClick={() => handleStrategySave(strat.id)}
                                                        disabled={savingStrategy === strat.id}
                                                        className="bg-gradient-to-r from-purple-500 to-purple-600 hover:from-purple-600 hover:to-purple-700 text-white shadow-md shadow-purple-500/20 transition-all rounded-lg font-medium"
                                                    >
                                                        {savingStrategy === strat.id ? 'Đang lưu...' : 'Lưu lại'}
                                                    </Button>
                                                </div>
                                            </TableCell>
                                        </TableRow>
                                    ))}
                                    {strategies.length === 0 && (
                                        <TableRow>
                                            <TableCell colSpan={4} className="text-center py-10 text-slate-500 dark:text-[#22c55e]">
                                                Chưa có dữ liệu chiến lược
                                            </TableCell>
                                        </TableRow>
                                    )}
                                </TableBody>
                            </Table>
                        </div>
                    )}
                </CardContent>
            </Card>
        </div>
    );
}