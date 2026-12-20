"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, UserMinus } from "lucide-react";
import { useRouter } from "next/navigation";
import { Controller, useForm, useWatch, type Control } from "react-hook-form";
import { z } from "zod";

import { PageHeader } from "@/components/page-header";
import { ErrorAlert } from "@/components/query-state";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Field,
  FieldContent,
  FieldDescription,
  FieldError,
  FieldGroup,
  FieldLabel,
  FieldLegend,
  FieldSet,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { api } from "@/lib/api";
import { REQUEST_TYPE_LABEL } from "@/lib/labels";
import type { Employee, RequestType } from "@/lib/types";

const REQUEST_TYPES = ["ONBOARDING", "INTERNAL_TRANSFER", "OFFBOARDING"] as const satisfies readonly RequestType[];
const REASON_MAX_LENGTH = 500;

const schema = z
  .object({
    type: z.enum(REQUEST_TYPES),
    employee_id: z.string().min(1, "Chọn nhân sự"),
    to_department: z.string(),
    to_title: z.string(),
    handover_keep_old_access: z.boolean(),
    reason: z.string().max(REASON_MAX_LENGTH, `Tối đa ${REASON_MAX_LENGTH} ký tự`),
  })
  .refine((values) => values.type === "OFFBOARDING" || (values.to_department && values.to_title), {
    message: "Chọn phòng ban và chức danh mới",
    path: ["to_title"],
  });

type FormValues = z.infer<typeof schema>;
type FormControl = Control<FormValues>;

const describeEmployee = (employee: Employee) =>
  employee.status === "TERMINATED"
    ? `${employee.full_name} (${employee.email}, đã nghỉ)`
    : `${employee.full_name} (${employee.email})`;

function RequestTypeField({ control }: { control: FormControl }) {
  return (
    <Controller
      control={control}
      name="type"
      render={({ field }) => (
        <FieldSet>
          <FieldLegend variant="label">Loại yêu cầu</FieldLegend>
          <ToggleGroup
            type="single"
            variant="outline"
            spacing={0}
            value={field.value}
            // Radix sends "" when the active item is pressed again; a request always has a type.
            onValueChange={(value) => value && field.onChange(value)}
          >
            {REQUEST_TYPES.map((type) => (
              <ToggleGroupItem key={type} value={type}>
                {REQUEST_TYPE_LABEL[type]}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
        </FieldSet>
      )}
    />
  );
}

function SelectField({
  control,
  name,
  label,
  placeholder,
  options,
  isDisabled = false,
  onValueChanged,
}: {
  control: FormControl;
  name: "employee_id" | "to_department" | "to_title";
  label: string;
  placeholder: string;
  options: { value: string; label: string }[];
  isDisabled?: boolean;
  onValueChanged?: () => void;
}) {
  return (
    <Controller
      control={control}
      name={name}
      render={({ field, fieldState }) => (
        <Field data-invalid={fieldState.invalid} data-disabled={isDisabled}>
          <FieldLabel htmlFor={name}>{label}</FieldLabel>
          <Select
            value={field.value}
            disabled={isDisabled}
            onValueChange={(value) => {
              field.onChange(value);
              onValueChanged?.();
            }}
          >
            <SelectTrigger id={name} aria-invalid={fieldState.invalid} className="w-full" onBlur={field.onBlur}>
              <SelectValue placeholder={placeholder} />
            </SelectTrigger>
            <SelectContent>
              <SelectGroup>
                {options.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectGroup>
            </SelectContent>
          </Select>
          {fieldState.error && <FieldError errors={[fieldState.error]} />}
        </Field>
      )}
    />
  );
}

export default function NewRequestPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const employees = useQuery({ queryKey: ["employees"], queryFn: api.listEmployees });
  const roles = useQuery({ queryKey: ["roles"], queryFn: api.listRoles });

  const { register, handleSubmit, control, setValue, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      type: "ONBOARDING",
      employee_id: "",
      to_department: "",
      to_title: "",
      handover_keep_old_access: false,
      reason: "",
    },
  });

  const create = useMutation({
    mutationFn: (values: FormValues) =>
      api.createRequest({
        type: values.type,
        employee_id: values.employee_id,
        to_role: values.type === "OFFBOARDING" ? null : { department: values.to_department, title: values.to_title },
        handover_keep_old_access: values.type === "INTERNAL_TRANSFER" && values.handover_keep_old_access,
        reason: values.reason.trim() || null,
      }),
    onSuccess: (request) => {
      queryClient.invalidateQueries({ queryKey: ["requests"] });
      router.push(`/requests/${request.id}`);
    },
  });

  const [type, department, employeeId] = useWatch({ control, name: ["type", "to_department", "employee_id"] });
  const employee = employees.data?.find((candidate) => candidate.id === employeeId);
  const employeeOptions = employees.data?.map((item) => ({ value: item.id, label: describeEmployee(item) })) ?? [];
  const departmentOptions = [...new Set(roles.data?.map((role) => role.department))].map((name) => ({ value: name, label: name }));
  const titleOptions =
    roles.data?.filter((role) => role.department === department).map((role) => ({ value: role.title, label: role.title })) ?? [];
  const currentRole = type === "ONBOARDING" || !employee ? "" : `${employee.department} / ${employee.title}`;
  const currentRolePlaceholder = type === "ONBOARDING" ? "Nhân sự mới, chưa có vai trò" : "Tự điền sau khi chọn nhân sự";
  const lookupError = employees.error ?? roles.error;

  return (
    <>
      <PageHeader
        title="Tạo yêu cầu"
        description="Yêu cầu được lưu ở trạng thái DRAFT. Chưa có thay đổi nào trên hệ thống thật cho tới khi IT_ADMIN duyệt."
      />

      {lookupError && <ErrorAlert title="Không tải được danh sách nhân sự và vai trò" error={lookupError} />}

      <Card className="max-w-2xl">
        <form onSubmit={handleSubmit((values) => create.mutate(values))} className="flex flex-col gap-4">
          <CardContent className="pt-6">
            <FieldGroup>
              <RequestTypeField control={control} />

              <SelectField
                control={control}
                name="employee_id"
                label="Nhân sự"
                placeholder={employees.isPending ? "Đang tải…" : "Chọn nhân sự"}
                options={employeeOptions}
                isDisabled={employees.isPending}
              />

              <Field>
                <FieldLabel htmlFor="current_role">Phòng ban và chức danh hiện tại</FieldLabel>
                <Input id="current_role" value={currentRole} placeholder={currentRolePlaceholder} readOnly />
              </Field>

              {type === "OFFBOARDING" ? (
                <Alert>
                  <UserMinus />
                  <AlertTitle>Thu hồi toàn bộ quyền</AlertTitle>
                  <AlertDescription>
                    Offboarding gỡ mọi quyền của nhân sự trên Google Workspace, GitHub, Jira và ERP.
                  </AlertDescription>
                </Alert>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2">
                  <SelectField
                    control={control}
                    name="to_department"
                    label="Phòng ban mới"
                    placeholder="Chọn phòng ban"
                    options={departmentOptions}
                    onValueChanged={() => setValue("to_title", "")}
                  />
                  <SelectField
                    control={control}
                    name="to_title"
                    label="Chức danh mới"
                    placeholder={department ? "Chọn chức danh" : "Chọn phòng ban trước"}
                    options={titleOptions}
                    isDisabled={!department}
                  />
                </div>
              )}

              {type === "INTERNAL_TRANSFER" && (
                <Controller
                  control={control}
                  name="handover_keep_old_access"
                  render={({ field }) => (
                    <Field orientation="horizontal">
                      <Checkbox
                        id="handover_keep_old_access"
                        checked={field.value}
                        onCheckedChange={(checked) => field.onChange(checked === true)}
                      />
                      <FieldContent>
                        <FieldLabel htmlFor="handover_keep_old_access">Giữ quyền vai trò cũ 30 ngày để bàn giao</FieldLabel>
                        <FieldDescription>Rule Engine sẽ kiểm tra SoD trên tập quyền cộng dồn.</FieldDescription>
                      </FieldContent>
                    </Field>
                  )}
                />
              )}

              <Field data-invalid={Boolean(formState.errors.reason)}>
                <FieldLabel htmlFor="reason">Lý do hoặc ghi chú</FieldLabel>
                <Textarea
                  id="reason"
                  rows={3}
                  placeholder="Ví dụ: chuyển sang nhóm Platform từ 02/01, cần bàn giao dự án FIN"
                  aria-invalid={Boolean(formState.errors.reason)} {...register("reason")} />
                {formState.errors.reason && <FieldError errors={[formState.errors.reason]} />}
              </Field>

              {create.error && <ErrorAlert title="Không tạo được yêu cầu" error={create.error} />}
            </FieldGroup>
          </CardContent>
          <CardFooter className="gap-2">
            <Button type="submit" disabled={create.isPending}>
              {create.isPending ? <Spinner data-icon="inline-start" /> : <Plus data-icon="inline-start" />}
              Tạo yêu cầu
            </Button>
            <Button type="button" variant="outline" onClick={() => router.back()}>
              Hủy
            </Button>
          </CardFooter>
        </form>
      </Card>
    </>
  );
}
