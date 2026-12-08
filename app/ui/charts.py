"""Presentation-only charts; receives the existing analytics report unchanged."""
from matplotlib.figure import Figure
from app.models import SEVERITIES, STATUSES
from app.ui.widgets import BG, TEXT, MUTED, LINE

def analytics_figure(data):
    fig=Figure(figsize=(10,6),layout='constrained',facecolor=BG)
    grid=fig.add_gridspec(2,2)
    axes=[fig.add_subplot(grid[0,0]),fig.add_subplot(grid[0,1]),fig.add_subplot(grid[1,:])]
    for ax in axes:
        ax.set_facecolor(BG);ax.tick_params(colors=MUTED,labelsize=10)
        for spine in ax.spines.values():spine.set_color(LINE)
        ax.spines[['top','right']].set_visible(False)
    for ax,key,title,labels,colors in [(axes[0],'severity','Критичность',SEVERITIES,['#fb9aab','#e7ac94','#e9c28c','#bfc2cf']),(axes[1],'status','Текущий статус',STATUSES,['#c0c7d9','#cab2f4','#e9c28c','#82d9b0'])]:
        values=[data[key][k] for k in labels]
        ax.barh(list(labels.values()),values,color=colors,height=.45);ax.invert_yaxis();ax.set_title(title,color=TEXT,loc='left',pad=16);ax.set_xlabel('Количество ошибок',color=MUTED)
        ax.xaxis.get_major_locator().set_params(integer=True)
        for i,value in enumerate(values):ax.annotate(str(value),(value,i),xytext=(5,0),textcoords='offset points',va='center',color=TEXT)
        ax.set_xlim(0,max(values+[1])*1.25)
    ax=axes[2]
    ax.plot(data['months'],data['registered'],color='#c37791',marker='o',label='Регистрация')
    ax.plot(data['months'],data['closed'],color='#82d9b0',marker='o',label='Последнее закрытие')
    ax.set_title('События за период',color=TEXT,loc='left');ax.set_ylim(bottom=0);ax.yaxis.get_major_locator().set_params(integer=True)
    ax.set_xticks(range(0,len(data['months']),max(1,(len(data['months'])+11)//12)))
    legend=ax.legend(facecolor=BG,edgecolor=LINE,labelcolor=TEXT)
    return fig
