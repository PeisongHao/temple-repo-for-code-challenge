import { Table } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { MonthlyMrr } from "../types/mrr";

interface MrrTableProps {
  data: MonthlyMrr[];
}

export default function MrrTable({ data }: MrrTableProps) {
  const columns: ColumnsType<MonthlyMrr> = [
    {
      title: "Month",
      dataIndex: "month",
      key: "month",
      render: (month: number) => `Month ${month}`,
    },
    {
      title: "MRR Amount",
      dataIndex: "mrr_amount",
      key: "mrr_amount",
      align: "right",
      render: (amount: number) => `$${amount.toLocaleString()}`,
    },
  ];

  return (
    <div className="panel">
      <div className="panel-header">
        <h2>MRR Table</h2>
        <p>Monthly recurring revenue by simulated month.</p>
      </div>

      <Table
        rowKey="month"
        columns={columns}
        dataSource={data}
        pagination={false}
      />
    </div>
  );
}