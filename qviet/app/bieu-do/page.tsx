"use client";

import React, { useEffect, useState, useMemo } from 'react';
import ReactECharts from 'echarts-for-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { useTheme } from 'next-themes';

export default function BieuDoPage() {
    const [data, setData] = useState<any[]>([]);
    const [clusters, setClusters] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const { resolvedTheme } = useTheme();
    const textColor = resolvedTheme === 'dark' ? '#e2e8f0' : '#475569';
    const axisLineColor = resolvedTheme === 'dark' ? '#334155' : '#cbd5e1';

    useEffect(() => {
        fetch('/api/results')
            .then(res => res.json())
            .then(res => {
                setData(res.data || []);
                setClusters(res.clusters || []);
                setLoading(false);
            })
            .catch(err => {
                console.error(err);
                setLoading(false);
            });
    }, []);

    const colors = ['#4f46e5', '#f59e0b', '#3b82f6', '#ef4444', '#10b981', '#8b5cf6', '#ec4899', '#14b8a6', '#f97316'];

    // ColorMap ổn định: mỗi tên cụm → 1 màu cố định, đồng bộ trên tất cả biểu đồ
    const colorMap = useMemo(() => {
        const map: Record<string, string> = {};
        clusters.forEach((c, idx) => {
            map[c.name] = colors[idx % colors.length];
        });
        return map;
    }, [clusters]);

    // 1. Pie Chart
    const pieData = useMemo(() => {
        const counts: Record<string, number> = {};
        data.forEach(d => { counts[d.clusterName] = (counts[d.clusterName] || 0) + 1; });
        return Object.keys(counts).map(key => ({
            name: key,
            value: counts[key],
            itemStyle: { color: colorMap[key] || '#999' }
        }));
    }, [data]);

    const pieOption = {
        tooltip: { trigger: 'item', formatter: '{b}<br/>{c} khách hàng ({d}%)' },
        legend: { orient: 'vertical', right: 10, top: 'center', textStyle: { color: textColor } },
        series: [{
            type: 'pie',
            radius: ['0%', '70%'],
            center: ['40%', '50%'],
            data: pieData,
            label: { show: true, formatter: '{d}%', position: 'inner', color: '#fff', fontWeight: 'bold' }
        }]
    };

    // 2. Scatter Chart
    const scatterOption = useMemo(() => ({
        tooltip: {
            trigger: 'item',
            formatter: (params: any) => `${params.seriesName}<br/>Tổng giá trị: ${params.value[0]}<br/>Số lượng: ${params.value[1]}`
        },
        legend: { top: 0, textStyle: { color: textColor } },
        xAxis: { type: 'value', name: 'Tổng giá trị mua hàng', nameLocation: 'middle', nameGap: 30, splitLine: { show: false }, axisLabel: { color: textColor }, nameTextStyle: { color: textColor }, axisLine: { lineStyle: { color: axisLineColor } } },
        yAxis: { type: 'value', name: 'Tổng số lượng sản phẩm mua', nameLocation: 'middle', nameGap: 45, splitLine: { show: false }, axisLabel: { color: textColor }, nameTextStyle: { color: textColor }, axisLine: { lineStyle: { color: axisLineColor } } },
        series: clusters.map(cluster => ({
            name: cluster.name,
            type: 'scatter',
            data: data.filter(d => d.clusterName === cluster.name).map(d => [parseFloat(d.totalPrice), parseFloat(d.totalQuantity)]),
            itemStyle: { color: colorMap[cluster.name] || '#999' }
        }))
    }), [data, clusters, textColor, axisLineColor]);

    // 3. Stacked Bar Chart
    const barOption = useMemo(() => {
        const clusterNames = clusters.map(c => c.name);
        const avgQuantity: number[] = [], avgPrice: number[] = [], avgInvoices: number[] = [], avgFreq: number[] = [];
        clusterNames.forEach(name => {
            const g = data.filter(d => d.clusterName === name);
            if (!g.length) { avgQuantity.push(0); avgPrice.push(0); avgInvoices.push(0); avgFreq.push(0); return; }
            avgQuantity.push(Math.round(g.reduce((s, d) => s + parseFloat(d.totalQuantity || 0), 0) / g.length));
            avgPrice.push(Math.round(g.reduce((s, d) => s + parseFloat(d.totalPrice || 0), 0) / g.length));
            avgInvoices.push(Math.round(g.reduce((s, d) => s + parseInt(d.numInvoices || 0), 0) / g.length));
            avgFreq.push(Math.round(g.reduce((s, d) => s + parseFloat(d.frequency || 0), 0) / g.length));
        });
        return {
            tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
            legend: { top: 0, textStyle: { fontSize: 11, color: textColor } },
            grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
            xAxis: { type: 'category', data: clusterNames, axisLabel: { interval: 0, rotate: 15, color: textColor }, axisLine: { lineStyle: { color: axisLineColor } } },
            yAxis: { type: 'value', splitLine: { show: false }, axisLabel: { color: textColor }, axisLine: { lineStyle: { color: axisLineColor } } },
            series: [
                { name: 'Số lượng sản phẩm', type: 'bar', stack: 'total', itemStyle: { color: '#8b5cf6' }, data: avgQuantity },
                { name: 'Tổng giá trị hóa đơn', type: 'bar', stack: 'total', itemStyle: { color: '#f59e0b' }, data: avgPrice },
                { name: 'Tổng số hóa đơn', type: 'bar', stack: 'total', itemStyle: { color: '#3b82f6' }, data: avgInvoices },
                { name: 'Tần suất', type: 'bar', stack: 'total', itemStyle: { color: '#ec4899' }, data: avgFreq }
            ],
            // Bar chart dùng màu theo tên cụm trên trục X
            color: clusterNames.map(name => colorMap[name] || '#999')
        };
    }, [data, clusters, textColor, axisLineColor]);

    // 4. Funnel - rank-based width để tạo tam giác đều
    const funnelOption = useMemo(() => {
        const sorted = clusters.map((c, i) => ({
            name: c.name,
            actualCount: data.filter(d => d.clusterName === c.name).length,
            colorIdx: i
        })).sort((a, b) => b.actualCount - a.actualCount); // Lớn nhất ở trên

        const n = sorted.length;
        const funnelData = sorted.map((item, idx) => ({
            // Rank-based: mỗi tầng cách đều nhau → hình tam giác đều
            value: Math.round(100 - (idx * (100 / n))),
            name: item.name,
            label: { formatter: `${item.actualCount}` },
            itemStyle: { color: colorMap[item.name] || '#999' }
        }));

        return {
            tooltip: {
                trigger: 'item',
                formatter: (params: any) => {
                    const orig = sorted[sorted.findIndex(s => s.name === params.name)];
                    return `${params.name}<br/>Số khách: <b>${orig?.actualCount ?? ''}</b>`;
                }
            },
            legend: {
                orient: 'vertical',
                right: '2%',
                top: 'center',
                textStyle: { fontSize: 11, color: textColor },
                icon: 'circle'
            },
            series: [{
                name: 'Khách hàng',
                type: 'funnel',
                left: '5%',
                top: 20,
                bottom: 10,
                width: '58%',
                min: 0,
                minSize: '0%',   // Nhọn hoàn toàn ở dưới
                maxSize: '100%',
                sort: 'descending',    // Lớn ở trên, nhỏ ở dưới
                funnelAlign: 'center', // Cân hai bên → tam giác đều
                gap: 2,
                label: {
                    show: true,
                    position: 'inside',
                    color: '#fff',
                    fontWeight: 'bold',
                    fontSize: 12
                },
                labelLine: { show: false },
                itemStyle: { borderColor: '#fff', borderWidth: 2 },
                emphasis: { label: { fontSize: 14 }, itemStyle: { opacity: 0.85 } },
                data: funnelData
            }]
        };
    }, [data, clusters, textColor]);

    if (loading) return <div className="p-8 text-center text-slate-500 dark:text-[#22c55e] font-bold">Đang khởi tạo biểu đồ...</div>;

    return (
        <div className="p-8 space-y-8 bg-gradient-to-br from-fuchsia-100 via-purple-100 to-indigo-100 dark:from-[#0a0a0a] dark:via-[#111111] dark:to-[#0a0a0a] min-h-screen font-sans transition-all duration-500">
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-8">
                {/* Scatter */}
                <Card className="shadow-2xl shadow-indigo-200/50 dark:shadow-none border-4 border-white dark:border-[#2a2a2a] bg-white/90 dark:bg-[#121212]/80 backdrop-blur-xl rounded-3xl overflow-hidden hover:-translate-y-1 transition-transform duration-300">
                    <CardHeader className="bg-gradient-to-r from-fuchsia-50 to-purple-50 dark:from-[#161616] dark:to-[#1a1a1a] border-b border-white dark:border-[#222]">
                        <CardTitle className="text-[15px] text-fuchsia-700 dark:text-[#4ade80] font-black uppercase tracking-[0.05em] drop-shadow-sm">
                            Biểu đồ phân tán: Tổng giá trị và số lượng sản phẩm mua
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="p-4">
                        <ReactECharts option={scatterOption} style={{ height: '350px', width: '100%' }} />
                    </CardContent>
                </Card>

                {/* Pie */}
                <Card className="shadow-2xl shadow-indigo-200/50 dark:shadow-none border-4 border-white dark:border-[#2a2a2a] bg-white/90 dark:bg-[#121212]/80 backdrop-blur-xl rounded-3xl overflow-hidden hover:-translate-y-1 transition-transform duration-300">
                    <CardHeader className="bg-gradient-to-r from-fuchsia-50 to-purple-50 dark:from-[#161616] dark:to-[#1a1a1a] border-b border-white dark:border-[#222]">
                        <CardTitle className="text-[15px] text-fuchsia-700 dark:text-[#4ade80] font-black uppercase tracking-[0.05em] drop-shadow-sm">
                            Biểu đồ tròn: Phân bổ khách hàng theo cụm
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="p-4">
                        <ReactECharts option={pieOption} style={{ height: '350px', width: '100%' }} />
                    </CardContent>
                </Card>

                {/* Stacked Bar */}
                <Card className="shadow-2xl shadow-indigo-200/50 dark:shadow-none border-4 border-white dark:border-[#2a2a2a] bg-white/90 dark:bg-[#121212]/80 backdrop-blur-xl rounded-3xl overflow-hidden hover:-translate-y-1 transition-transform duration-300">
                    <CardHeader className="bg-gradient-to-r from-fuchsia-50 to-purple-50 dark:from-[#161616] dark:to-[#1a1a1a] border-b border-white dark:border-[#222]">
                        <CardTitle className="text-[15px] text-fuchsia-700 dark:text-[#4ade80] font-black uppercase tracking-[0.05em] drop-shadow-sm">
                            Biểu đồ cột xếp chồng: Các chỉ số trung bình theo cụm
                        </CardTitle>
                        <p className="text-xs font-semibold text-purple-600 dark:text-[#22c55e] mt-1 italic">💡 Click vào chú thích để bật/tắt từng tiêu chí.</p>
                    </CardHeader>
                    <CardContent className="p-4">
                        <ReactECharts option={barOption} style={{ height: '350px', width: '100%' }} />
                    </CardContent>
                </Card>

                {/* Funnel - Tam giác */}
                <Card className="shadow-2xl shadow-indigo-200/50 dark:shadow-none border-4 border-white dark:border-[#2a2a2a] bg-white/90 dark:bg-[#121212]/80 backdrop-blur-xl rounded-3xl overflow-hidden hover:-translate-y-1 transition-transform duration-300">
                    <CardHeader className="bg-gradient-to-r from-fuchsia-50 to-purple-50 dark:from-[#161616] dark:to-[#1a1a1a] border-b border-white dark:border-[#222]">
                        <CardTitle className="text-[15px] text-fuchsia-700 dark:text-[#4ade80] font-black uppercase tracking-[0.05em] drop-shadow-sm">
                            Biểu đồ phễu: Phân bổ số lượng khách hàng theo cụm
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="p-4">
                        <ReactECharts option={funnelOption} style={{ height: '350px', width: '100%' }} />
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}