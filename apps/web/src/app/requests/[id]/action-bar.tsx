"use client";

import { Check, FlaskConical, Send, Undo2, X, type LucideIcon } from "lucide-react";
import Link from "next/link";
import type { ComponentProps } from "react";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import type { AccessRequest } from "@/lib/types";

export type RequestAction = "dryRun" | "submit" | "approve" | "reject" | "rollback";

type ButtonVariant = ComponentProps<typeof Button>["variant"];

interface ActionButtonProps {
  icon: LucideIcon;
  label: string;
  variant?: ButtonVariant;
  isRunning: boolean;
  isDisabled: boolean;
}

function ActionIcon({ icon: Icon, isRunning }: { icon: LucideIcon; isRunning: boolean }) {
  return isRunning ? <Spinner data-icon="inline-start" /> : <Icon data-icon="inline-start" />;
}

function ActionButton({ icon, label, variant, isRunning, isDisabled, onRun }: ActionButtonProps & { onRun: () => void }) {
  return (
    <Button variant={variant} disabled={isDisabled} onClick={onRun}>
      <ActionIcon icon={icon} isRunning={isRunning} />
      {label}
    </Button>
  );
}

/** A state-mutating action the admin has to confirm before it runs on the real systems. */
function ConfirmedActionButton({
  icon,
  label,
  variant,
  isRunning,
  isDisabled,
  confirmTitle,
  confirmDescription,
  onConfirm,
}: ActionButtonProps & { confirmTitle: string; confirmDescription: string; onConfirm: () => void }) {
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant={variant} disabled={isDisabled}>
          <ActionIcon icon={icon} isRunning={isRunning} />
          {label}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{confirmTitle}</AlertDialogTitle>
          <AlertDialogDescription>{confirmDescription}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Hủy</AlertDialogCancel>
          <AlertDialogAction onClick={onConfirm}>{label}</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

const Hint = ({ children }: { children: string }) => <p className="text-sm text-muted-foreground">{children}</p>;

interface ActionBarProps {
  request: AccessRequest;
  isAdmin: boolean;
  hasSession: boolean;
  pendingAction: RequestAction | undefined;
  onAction: (action: RequestAction) => void;
}

export function ActionBar({ request, isAdmin, hasSession, pendingAction, onAction }: ActionBarProps) {
  if (!hasSession) {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <Hint>Chưa chọn vai trò nên chưa thao tác được.</Hint>
        <Button variant="outline" size="sm" asChild>
          <Link href="/login">Chọn vai trò demo</Link>
        </Button>
      </div>
    );
  }

  const isBusy = pendingAction !== undefined;
  const state = { isDisabled: isBusy };
  const run = (action: RequestAction) => () => onAction(action);
  const isRunning = (action: RequestAction) => pendingAction === action;

  if (request.status === "DRAFT") {
    return <ActionButton icon={FlaskConical} label="Chạy Dry-run" isRunning={isRunning("dryRun")} onRun={run("dryRun")} {...state} />;
  }

  if (request.status === "DRY_RUN") {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <ActionButton icon={Send} label="Gửi duyệt" isRunning={isRunning("submit")} onRun={run("submit")} {...state} />
        <ActionButton
          icon={FlaskConical}
          label="Chạy lại Dry-run"
          variant="outline"
          isRunning={isRunning("dryRun")}
          onRun={run("dryRun")}
          {...state}
        />
      </div>
    );
  }

  if (request.status === "PENDING_HITL") {
    if (!isAdmin) return <Hint>Đang chờ IT_ADMIN duyệt.</Hint>;
    const isBlocked = request.dry_run?.sod_violations.some((violation) => violation.severity === "CRITICAL") ?? false;
    return (
      <div className="flex flex-wrap items-center gap-2">
        <ConfirmedActionButton
          icon={Check}
          label="Duyệt và thực thi"
          isRunning={isRunning("approve")}
          isDisabled={isBusy || isBlocked}
          confirmTitle="Thực thi các thay đổi quyền?"
          confirmDescription="Quyền sẽ được cấp và thu hồi trên Google Workspace, GitHub, Jira và ERP. Hệ thống lưu snapshot để có thể rollback."
          onConfirm={run("approve")}
        />
        <ActionButton icon={X} label="Từ chối" variant="outline" isRunning={isRunning("reject")} onRun={run("reject")} {...state} />
        {isBlocked && <Hint>Không thể thực thi khi còn xung đột SoD mức CRITICAL.</Hint>}
      </div>
    );
  }

  if (request.status === "EXECUTED") {
    if (!isAdmin) return <Hint>Đã thực thi. Chỉ IT_ADMIN được rollback.</Hint>;
    return (
      <ConfirmedActionButton
        icon={Undo2}
        label="Rollback"
        variant="destructive"
        isRunning={isRunning("rollback")}
        confirmTitle="Rollback yêu cầu này?"
        confirmDescription="Toàn bộ quyền của nhân sự sẽ trở về snapshot trước khi thực thi."
        onConfirm={run("rollback")}
        {...state}
      />
    );
  }

  return null;
}
