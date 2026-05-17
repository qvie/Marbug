"use client";
import ReactECharts from "echarts-for-react";

export const FunnelChart = () => {
    const option = {
        title: { text: 'Phễu chuyển đổi', left: 'center', textStyle: { fontSize: 14 } },
        tooltip: { trigger: 'item', formatter: '{a} <br/>{b} : {c}%' },
        legend: { data: ['Truy cập', 'Quan tâm', 'Đăng ký', 'Mua hàng', 'Trung thành'], bottom: '0', textStyle: { fontSize: 10 } },
        series: [{
            name: 'Funnel',
            type: 'funnel',
            left: '10%',
            top: 40,
            bottom: 60,
            width: '80%',
            min: 0,
            max: 100,
            minSize: '0%',
            maxSize: '100%',
            sort: 'descending',
            gap: 2,
            label: { show: true, position: 'inside' },
            labelLine: { length: 10, lineStyle: { width: 1, type: 'solid' } },
            itemStyle: { borderColor: '#fff', borderWidth: 1 },
            emphasis: { label: { fontSize: 20 } },
            data: [
                { value: 60, name: 'Mua hàng' },
                { value: 40, name: 'Trung thành' },
                { value: 80, name: 'Đăng ký' },
                { value: 100, name: 'Truy cập' },
                { value: 90, name: 'Quan tâm' }
            ]
        }]
    };

    return <ReactECharts option={option} style={{ height: '100%', width: '100%' }} />;
};
