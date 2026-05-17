"use client";

import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Upload, CheckCircle2, FileText, Info } from 'lucide-react';
import { toast } from 'sonner';

export default function NhapDuLieuPage() {
    const [file, setFile] = useState<File | null>(null);
    const [k, setK] = useState<number>(2);
    const [loading, setLoading] = useState(false);

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files.length > 0) {
            setFile(e.target.files[0]);
        }
    };

    const handleUpload = async () => {
        if (!file) {
            toast.error("Vui lòng chọn tệp CSV!");
            return;
        }

        setLoading(true);
        const formData = new FormData();
        formData.append("file", file);
        formData.append("k", k.toString());

        try {
            const res = await fetch("/api/run-pipeline", {
                method: "POST",
                body: formData,
            });
            const data = await res.json();
            
            if (res.ok) {
                toast.success("Phân cụm thành công!");
                console.log("Result:", data);
                // Redirect can be handled here later
                window.location.href = '/ket-qua';
            } else {
                toast.error("Lỗi: " + (data.error || "Không xác định"));
            }
        } catch (error) {
            toast.error("Đã xảy ra lỗi hệ thống khi phân tích.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen p-8 bg-gradient-to-br from-fuchsia-100 via-purple-100 to-indigo-100 dark:from-[#0a0a0a] dark:via-[#111111] dark:to-[#0a0a0a] font-sans">
            <div className="max-w-4xl mx-auto space-y-10">
                <Card className="border-4 border-white dark:border-[#2a2a2a] shadow-2xl shadow-indigo-200/50 rounded-3xl overflow-hidden bg-white dark:bg-[#121212]/80 dark:bg-[#121212]/90 backdrop-blur-xl">
                    <CardContent className="pt-8 space-y-8">
                        <div className="space-y-3">
                            <Label htmlFor="csvFile" className="font-bold text-purple-900 dark:text-[#4ade80] text-lg">
                                Tệp CSV dữ liệu khách hàng
                            </Label>
                            <div className="relative group">
                                <Label htmlFor="csvFile" className="cursor-pointer flex flex-col items-center justify-center w-full h-40 border-2 border-dashed border-fuchsia-300 dark:border-[#333] hover:border-fuchsia-500 bg-white dark:bg-[#121212]/60 dark:bg-[#1a1a1a]/80 hover:bg-fuchsia-50/80 rounded-3xl transition-all group shadow-sm">
                                    <div className="p-4 bg-gradient-to-br from-fuchsia-100 to-purple-100 rounded-2xl mb-3 group-hover:scale-110 transition-transform shadow-sm">
                                        <Upload className="w-8 h-8 text-fuchsia-600" />
                                    </div>
                                    <p className="font-bold text-purple-900 dark:text-[#4ade80] text-lg tracking-tight">{file ? file.name : "Nhấn vào đây để chọn tệp CSV"}</p>
                                    <p className="text-sm font-semibold text-fuchsia-600 mt-1">{file ? "✅ Tệp đã được chuẩn bị sẵn sàng" : "Chỉ hỗ trợ chuẩn định dạng .csv"}</p>
                                </Label>
                                <Input 
                                    id="csvFile" 
                                    type="file" 
                                    accept=".csv" 
                                    onChange={handleFileChange}
                                    className="hidden"
                                />
                            </div>
                        </div>

                        <div className="space-y-3">
                            <Label htmlFor="kValue" className="font-bold text-purple-900 dark:text-[#4ade80] text-lg">
                                Số cụm cần phân (K-Means)
                            </Label>
                            <Input 
                                id="kValue" 
                                type="number" 
                                value={k}
                                onChange={(e) => setK(parseInt(e.target.value) || 0)}
                                min={0}
                                className="border-2 border-purple-100 dark:border-[#2a2a2a] bg-white dark:bg-[#121212]/60 dark:bg-[#1a1a1a]/80 focus:ring-4 focus:ring-fuchsia-400/30 focus:border-fuchsia-400 rounded-2xl h-14 font-black text-2xl text-purple-900 dark:text-[#4ade80] shadow-inner px-5 transition-all w-1/3"
                            />
                        </div>

                        <Button 
                            onClick={handleUpload} 
                            disabled={loading || !file} 
                            className="w-full h-14 bg-gradient-to-r from-fuchsia-500 to-purple-600 hover:from-fuchsia-400 hover:to-purple-500 disabled:from-slate-300 disabled:to-slate-400 disabled:text-slate-100 text-white shadow-xl shadow-fuchsia-500/30 transition-all duration-300 rounded-2xl font-bold text-lg hover:scale-[1.02] active:scale-[0.98] mt-4"
                        >
                            <Upload className={`w-5 h-5 mr-3 ${loading ? 'animate-bounce' : ''}`} />
                            {loading ? "AI đang xử lý phân tích dữ liệu..." : "Tải Lên và Chạy Phân Tích"}
                        </Button>
                    </CardContent>
                </Card>

                <div className="space-y-5">
                    <h3 className="flex items-center text-purple-900 dark:text-[#4ade80] font-black text-2xl drop-shadow-sm ml-2">
                        <div className="w-2.5 h-8 bg-gradient-to-b from-fuchsia-500 to-purple-600 mr-3 rounded-full shadow-sm"></div>
                        Hướng Dẫn Nhập Liệu
                    </h3>

                    <Card className="bg-white dark:bg-[#121212]/80 dark:bg-[#121212]/90 backdrop-blur-xl border-4 border-white dark:border-[#2a2a2a] shadow-2xl shadow-purple-200/40 rounded-3xl">
                        <CardHeader className="pb-4 text-purple-900 dark:text-[#4ade80] flex flex-row items-center space-x-3 border-b border-purple-50 bg-white dark:bg-[#121212]/40 dark:bg-[#1a1a1a]/60 rounded-t-3xl">
                            <div className="p-2.5 bg-fuchsia-100 dark:bg-[#1a1a1a] rounded-2xl">
                                <FileText className="w-6 h-6 text-fuchsia-600 dark:text-fuchsia-400" />
                            </div>
                            <CardTitle className="text-xl font-bold tracking-tight">Định dạng file CSV tiêu chuẩn</CardTitle>
                        </CardHeader>
                        <CardContent className="space-y-8 pt-6">
                            <p className="text-base font-medium text-purple-800 dark:text-[#4ade80]">
                                File CSV đầu vào của bạn bắt buộc phải có <span className="text-fuchsia-600 font-bold border-b-2 border-fuchsia-200">5 cột dữ liệu</span> với tên chính xác:
                            </p>
                            
                            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
                                {["Invoice", "Quantity", "InvoiceDate", "Price", "Customer ID"].map(col => (
                                    <div key={col} className="bg-gradient-to-br from-white to-purple-50 dark:from-[#161616] dark:to-[#1a1a1a] px-5 py-3 border-2 border-white dark:border-[#2a2a2a] shadow-md shadow-fuchsia-500/5 rounded-2xl flex items-center space-x-3 transform transition-all hover:-translate-y-1 hover:shadow-lg">
                                        <CheckCircle2 className="w-5 h-5 text-emerald-500 drop-shadow-sm flex-shrink-0" />
                                        <span className="text-sm font-bold text-slate-800 dark:text-[#22c55e]">{col}</span>
                                    </div>
                                ))}
                            </div>

                            <div className="space-y-4">
                                <h4 className="text-base font-bold text-purple-900 dark:text-[#4ade80]">Chi tiết ý nghĩa từng cột:</h4>
                                <div className="space-y-0 text-sm text-slate-700 dark:text-[#22c55e] bg-white dark:bg-[#121212]/50 dark:bg-[#1a1a1a]/70 rounded-3xl border-2 border-white dark:border-[#2a2a2a] shadow-xl shadow-purple-100/50 overflow-hidden divide-y divide-purple-50">
                                    <div className="grid grid-cols-5 p-4 hover:bg-purple-50/50 dark:hover:bg-[#1e1e1e] transition-colors">
                                        <span className="font-bold text-fuchsia-700 col-span-1">Invoice</span>
                                        <span className="col-span-4 font-medium">Mã hóa đơn/đơn hàng (chuỗi hoặc số định danh duy nhất cho một lần mua)</span>
                                    </div>
                                    <div className="grid grid-cols-5 p-4 hover:bg-purple-50/50 dark:hover:bg-[#1e1e1e] transition-colors bg-purple-50/20 dark:bg-[#161616]">
                                        <span className="font-bold text-fuchsia-700 col-span-1">Quantity</span>
                                        <span className="col-span-4 font-medium">Số lượng sản phẩm trong hóa đơn (phải là số nguyên)</span>
                                    </div>
                                    <div className="grid grid-cols-5 p-4 hover:bg-purple-50/50 dark:hover:bg-[#1e1e1e] transition-colors">
                                        <span className="font-bold text-fuchsia-700 col-span-1">InvoiceDate</span>
                                        <span className="col-span-4 font-medium">Ngày mua hàng (hỗ trợ nhiều định dạng như YYYY-MM-DD hoặc YYYY/MM/DD HH:MM)</span>
                                    </div>
                                    <div className="grid grid-cols-5 p-4 hover:bg-purple-50/50 dark:hover:bg-[#1e1e1e] transition-colors bg-purple-50/20 dark:bg-[#161616]">
                                        <span className="font-bold text-fuchsia-700 col-span-1">Price</span>
                                        <span className="col-span-4 font-medium">Đơn giá hoặc Tổng giá trị dòng (số thập phân)</span>
                                    </div>
                                    <div className="grid grid-cols-5 p-4 hover:bg-purple-50/50 dark:hover:bg-[#1e1e1e] transition-colors">
                                        <span className="font-bold text-fuchsia-700 col-span-1">Customer ID</span>
                                        <span className="col-span-4 font-medium">Mã phân tách từng Khách Hàng riêng biệt</span>
                                    </div>
                                </div>
                            </div>

                            <div className="bg-gradient-to-r from-amber-50 to-orange-50 dark:from-[#2a1a00] dark:to-[#1f1200] border-2 border-white dark:border-[#332200] rounded-3xl p-6 flex gap-4 text-amber-900 dark:text-amber-500 shadow-xl shadow-amber-500/10">
                                <div className="bg-amber-100 dark:bg-[#442200] p-2 rounded-2xl h-fit">
                                    <Info className="w-6 h-6 flex-shrink-0 text-amber-600 dark:text-amber-500" />
                                </div>
                                <div className="space-y-3 text-sm">
                                    <p className="font-black text-amber-800 dark:text-amber-500 text-base">Yêu cầu tuyệt đối:</p>
                                    <ul className="space-y-2 list-none">
                                        <li className="flex items-center"><span className="w-1.5 h-1.5 rounded-full bg-amber-400 dark:bg-amber-500 mr-2.5"></span> Tên cột trong file <strong className="ml-1 text-amber-900 dark:text-amber-400">phải viết chính xác y như trên</strong> (có phân biệt chữ hoa thường).</li>
                                        <li className="flex items-center"><span className="w-1.5 h-1.5 rounded-full bg-amber-400 dark:bg-amber-500 mr-2.5"></span> File phải được lưu hệ chuẩn Unicode <strong className="ml-1 text-amber-900 dark:text-amber-400">CSV Comma Delimited</strong>.</li>
                                    </ul>
                                </div>
                            </div>
                        </CardContent>
                    </Card>
                </div>
            </div>
        </div>
    );
}