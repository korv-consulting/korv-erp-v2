import base64
import io
import xlsxwriter
from odoo import fields, models

class CraExport(models.TransientModel):
    _name='korv.cra.export'
    _description='Export CRA client'
    file_data=fields.Binary('Fichier',attachment=False,readonly=True)
    file_name=fields.Char('Nom',readonly=True)

    def _make_file(self,docs):
        first=docs._korv_collective(); days=docs._korv_export_days()
        data=io.BytesIO()
        with xlsxwriter.Workbook(data, {'in_memory':True,'strings_to_formulas':False,'strings_to_urls':False}) as wb:
            header=wb.add_format({'bold':True,'bg_color':'#173952','font_color':'#ffffff','text_wrap':True,'valign':'vcenter'})
            number=wb.add_format({'num_format':'0.00'})
            text=wb.add_format({'text_wrap':True,'valign':'top'})
            grid=wb.add_worksheet('CRA collectif')
            grid.write(0,0,first.company_id.name,header);grid.write(1,0,first.partner_id.name);grid.write(2,0,'Période %s au %s'%(first.period_start,first.period_end))
            grid.write(3,0,'A=Absence, C=Congé, R=Repos, F=Férié, H=Hors période travaillée ; valeurs en heures normales et HS.')
            heads=['MAD','Mission']+[d.strftime('%d/%m/%Y') for d in days]+['Jours travaillés','Absences (j)','Heures normales','HS réelles','Quantité facturable','Unité CRA']
            grid.write_row(5,0,heads,header);grid.set_row(5,32);grid.freeze_panes(6,2);grid.set_column(0,1,25);grid.set_column(2,1+len(days),13);grid.set_column(2+len(days),7+len(days),19)
            detail=wb.add_worksheet('Détail journalier');detail.write_row(0,0,['MAD','Mission','Date','Statut','Jours travaillés','Absences','Heures normales','HS','Quantité facturable','Observation'],header);detail.freeze_panes(1,3);detail.set_column(0,3,23);detail.set_column(4,8,17);detail.set_column(9,9,45)
            hs=wb.add_worksheet('Annexe HS');hs.write_row(0,0,['MAD','Mission','Date','Début (heure décimale)','Fin (heure décimale)','Nature','HS réelles','HS facturables','Motif'],header);hs.freeze_panes(1,3);hs.set_column(0,8,22)
            drow=hrow=1
            labels=dict(docs.env['korv.cra.day']._fields['status'].selection);kind=dict(docs.env['korv.cra.hs']._fields['kind'].selection)
            for i,r in enumerate(docs.sorted(lambda r:(r.employee_id.name or '',r.id)),6):
                grid.write_row(i,0,[r.employee_id.name,r.assignment_id.name]+[r._korv_grid(d) for d in days],text)
                grid.write_row(i,2+len(days),[sum(r.korv_day_ids.mapped('worked_days')),r.absence_days,r.korv_hours_normal,r.overtime_hours,r.quantity],number)
                grid.write(i,7+len(days),r.billing_unit or '')
                for day in r.korv_day_ids.sorted('day'):
                    detail.write_row(drow,0,[r.employee_id.name,r.assignment_id.name,str(day.day),labels.get(day.status,''),day.worked_days,day.absence_days,day.normal_hours,day.overtime_hours,day.billable_qty,day.note or ''],text);drow+=1
                    for line in day.hs_ids.sorted('start_hour'):
                        hs.write_row(hrow,0,[r.employee_id.name,r.assignment_id.name,str(day.day),line.start_hour,line.end_hour,kind.get(line.kind,''),line.hours,line.billable_hours,line.reason],text);hrow+=1
            grid.autofilter(5,0,5+len(docs),len(heads)-1)
            detail.autofilter(0,0,max(1,drow-1),9);hs.autofilter(0,0,max(1,hrow-1),8)
        wizard=self.create({'file_name':'CRA-%s-%s.xlsx'%(first.period_start,first.period_end),'file_data':base64.b64encode(data.getvalue())})
        return {'type':'ir.actions.act_url','target':'self','url':'/web/content?model=korv.cra.export&id=%d&field=file_data&filename_field=file_name&download=true'%wizard.id}
