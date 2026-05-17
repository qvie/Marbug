"use client";
import ReactECharts from "echarts-for-react";

export const ScatterNutrients = () => {
    const option = {
        title: { text: 'Phân tích hành vi người dùng', left: 'center', textStyle: { fontSize: 14 } },
        tooltip: { trigger: 'axis' },
        xAxis: { splitLine: { lineStyle: { type: 'dashed' } } },
        yAxis: { splitLine: { lineStyle: { type: 'dashed' } } },
        series: [{
            symbolSize: 20,
            data: [
                [10.0, 8.04], [8.0, 6.95], [13.0, 7.58], [9.0, 8.81], [11.0, 8.33],
                [14.0, 9.96], [6.0, 7.24], [4.0, 4.26], [12.0, 10.84], [7.0, 4.82], [5.0, 5.68]
            ],
            type: 'scatter'
        }]
    };

    return <ReactECharts option={option} style={{ height: '100%', width: '100%' }} />;
};
