"use client";
import ReactECharts from "echarts-for-react";

export const PieRichText = () => {
    const option = {
        title: { text: 'Nguồn dữ liệu Zizone', left: 'center', textStyle: { fontSize: 14 } },
        tooltip: { trigger: 'item' },
        legend: { orient: 'vertical', left: 'left', top: 'middle', textStyle: { fontSize: 10 } },
        series: [{
            name: 'Access From',
            type: 'pie',
            radius: '50%',
            data: [
                { value: 1048, name: 'Search Engine' },
                { value: 735, name: 'Direct' },
                { value: 580, name: 'Email' },
                { value: 484, name: 'Union Ads' },
                { value: 300, name: 'Video Ads' }
            ],
            emphasis: { itemStyle: { shadowBlur: 10, shadowOffsetX: 0, shadowColor: 'rgba(0, 0, 0, 0.5)' } }
        }]
    };

    return <ReactECharts option={option} style={{ height: '100%', width: '100%' }} />;
};
