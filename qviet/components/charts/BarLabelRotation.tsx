"use client";
import ReactECharts from "echarts-for-react";

export const BarLabelRotation = () => {
    const option = {
        title: { text: 'Hiệu suất hệ thống', left: 'center', textStyle: { fontSize: 14 } },
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
        xAxis: [{ type: 'category', data: ['Thứ 2', 'Thứ 3', 'Thứ 4', 'Thứ 5', 'Thứ 6', 'Thứ 7', 'CN'], axisTick: { alignWithLabel: true } }],
        yAxis: [{ type: 'value' }],
        series: [{
            name: 'Direct',
            type: 'bar',
            barWidth: '60%',
            data: [100, 52, 200, 334, 390, 330, 220],
            itemStyle: { color: '#cf2d56' }
        }]
    };

    return <ReactECharts option={option} style={{ height: '100%', width: '100%' }} />;
};
