"use client";
import ImportPanel from "@/components/ImportPanel";
import { PageTitle } from "@/components/ui";

export default function YouTube() {
  return (<><PageTitle title="YouTube import" sub="Inspect a public video, then attach your authorised copy and transcript." /><ImportPanel youtube /></>);
}
