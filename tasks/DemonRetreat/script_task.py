# This Python file uses the following encoding: utf-8
# @author runhey
# github https://github.com/runhey
from time import sleep
from datetime import timedelta, datetime, time
from cached_property import cached_property

from module.base.timer import Timer
from module.exception import TaskEnd
from module.logger import logger

from tasks.GameUi.game_ui import GameUi
from tasks.GameUi.page import page_main, page_hunt, page_shikigami_records, page_guild
from tasks.Component.GeneralBattle.general_battle import GeneralBattle
from tasks.Component.GeneralBattle.battle import Battle
from tasks.Component.GeneralBattle.battle_wait import battle_wait_options
from tasks.Component.GeneralBattle.config_general_battle import GeneralBattleConfig
from tasks.Component.GeneralInvite.general_invite import GeneralInvite
from tasks.Component.SwitchSoul.switch_soul import SwitchSoul
from tasks.DemonRetreat.assets import DemonRetreatAssets
from tasks.AbyssShadows.assets import AbyssShadowsAssets
from tasks.DemonRetreat.config import DemonRetreat

class ScriptTask(GameUi, Battle, GeneralBattle, SwitchSoul, DemonRetreatAssets, AbyssShadowsAssets):

    def run(self):
        """
        首领退治主函数
        """

        cfg: DemonRetreat = self.config.demon_retreat

        # 判断是否为周六，只有周六才可以进行退治
        current_date = datetime.now()
        current_day_of_week = current_date.weekday()  # Monday is 0 and Sunday is 6

        if current_day_of_week == 5:
            # 是周六，继续运行写好的任务代码
            pass
        else:
            # 不是周六
            if current_day_of_week < 5:
                # 周一至周五
                days_until_saturday = 5 - current_day_of_week
            else:
                # 周日
                days_until_saturday = 5 - current_day_of_week + 7

                # 设置下次运行时间
            self.custom_next_run(task='DemonRetreat', custom_time=cfg.demon_retreat_time.custom_run_time, time_delta=days_until_saturday)
            raise TaskEnd

        if cfg.switch_soul_config.enable:
            self.goto_page(page_shikigami_records)
            self.run_switch_soul(cfg.switch_soul_config.switch_group_team)
        if cfg.switch_soul_config.enable_switch_by_name:
            self.goto_page(page_shikigami_records)
            self.run_switch_soul_by_name(cfg.switch_soul_config.group_name, cfg.switch_soul_config.team_name)

        # 进入妖怪退治
        if not self.goto_demon_retreat():
            logger.warning("Failed to enter demon retreat")
            if self.appear_then_click(self.I_DEMON_BACK_CHECK, interval=1):
                pass
            self.goto_main()
            self.set_next_run(task='DemonRetreat', finish=False, server=True, success=False)
            raise TaskEnd

        # 首领退治战斗
        success = self.demon_retreat()

        # 战斗结束 回到寮信息界面 准备领取奖励
        # 先返回
        while 1:
            self.screenshot()
            if self.appear_then_click(self.I_PRAY, interval=1):
                logger.warning("Claim rewards")
            if self.appear_then_click(self.I_HUNT, interval=1):
                continue
            if self.appear_then_click(self.I_REWARD_ALL, interval=1.5):
                self.ui_reward_appear_click(True)
                logger.info('Claim rewards finished')
                break
            if self.appear(self.I_RANK_LSIT):
                logger.info("No rewards to claim")
                if self.appear_then_click(self.I_DEMON_BACK_CHECK, interval=1):
                    break

        # 保持好习惯，一个任务结束了就返回到庭院，方便下一任务的开始
        self.goto_main()

        # 设置下次运行时间
        if success:
            logger.info(f"The next time the demon retreat is next Saturday")
            self.custom_next_run(task='DemonRetreat', custom_time=cfg.demon_retreat_time.custom_run_time, time_delta=7)
        else:
            self.set_next_run(task="DemonRetreat", finish=True, server=True, success=False)

        raise TaskEnd



    def goto_demon_retreat(self) -> bool:
        """
        进入首领退治
        """
        cfg: DemonRetreat = self.config.demon_retreat
        logger.info("Entering demon_retreat")
        self.goto_page(page_guild)

        goto_demon_retreat_num = 0
        while 1:
            self.screenshot()
            # 进入神社
            if self.appear_then_click(self.I_SHRINE, interval=1):
                logger.info("Enter I_SHRINE")
                continue
            # 进入首领退治
            if self.appear_then_click(self.I_HUNT, interval=1.5):
                goto_demon_retreat_num += 1

            # 确保不离开退治
            if self.appear_then_click(self.I_QUIT_BACK, interval=1):
                pass
            if (self.appear(self.I_HUNT_CHECK)
                    or self.appear(self.I_DEMON_GATHER)
                    or self.is_in_prepare(False)):
                if self.appear_then_click(self.I_QUIT_BACK, interval=1):
                    pass
                logger.info("Enter demon_retreat success")
                return True

            # 周六打完了，但是迟到了只能领取奖励
            if self.appear_then_click(self.I_REWARD_ALL, interval=1):
                logger.info("Already challenged demon_retreat")
                sleep(1)
                if self.appear_then_click(self.I_DEMON_BACK_CHECK, interval=1):
                    pass
                logger.info(f"The next time the demon retreat is next Saturday")
                self.custom_next_run(task='DemonRetreat', custom_time=cfg.demon_retreat_time.custom_run_time,
                                     time_delta=7)
                raise TaskEnd

            if self.appear(self.I_RANK_LSIT):
                logger.info("Enter demon_retreat false")
                sleep(3)
                if self.appear_then_click(self.I_DEMON_BACK_CHECK, interval=1):
                    pass
                sleep(20)
            # 超过五次没有进入进入认为失败
            if goto_demon_retreat_num >= 5:
                break
        return False

    def demon_retreat(self):
        cfg: DemonRetreat = self.config.demon_retreat
        logger.hr('demon retreat', 2)

        # 来晚了直接进入战斗
        if not set(self.O_LATER_ENTER_CHECK.ocr(image=self.device.image)).intersection(set("集结")):
            logger.info("arrive later")
            self.ui_click_until_disappear(self.I_ENTER_FIRE, interval=1)
            self.device.stuck_record_add('BATTLE_STATUS_S')
            success = self.run_demon_battle(cfg.general_battle)
        else:
            # 等待进入战斗
            sleep(5)
            self.device.stuck_record_add('BATTLE_STATUS_S')
            self.wait_until_disappear(self.I_DEMON_GATHER)
            self.device.stuck_record_clear()
            self.device.stuck_record_add('BATTLE_STATUS_S')
            success = self.run_demon_battle(cfg.general_battle)

        # 首领退治是连续战斗: 一轮打完会自动接下一轮, 只有全部轮次打完才回到退治主界面(排行榜/祈愿).
        # 之前打完第一轮就直接去领奖, 停在第二轮战斗里60秒无操作被误判卡死(GameStuckError)
        for round_no in range(2, 7):
            if not self._wait_next_demon_round():
                break
            logger.info(f'Demon retreat round {round_no} start')
            success = self.run_demon_battle(cfg.general_battle) and success

        return success

    def _wait_next_demon_round(self) -> bool:
        """
        等待首领退治下一轮开始
        :return: True=下一轮已就绪(准备页或已在战斗中), False=已回到退治主界面(轮次打完)或等待超时
        """
        timer = Timer(90).start()
        logger.info('Wait for next demon retreat round')
        while 1:
            self.screenshot()
            # 回到退治主界面说明所有轮次打完, 交回 run() 的领奖循环
            # (判定与领奖循环一致, 保证出来后领奖循环能立刻接上)
            if self.appear(self.I_RANK_LSIT) or self.appear(self.I_PRAY) or self.appear(self.I_REWARD_ALL):
                logger.info('All demon retreat rounds finished')
                return False
            # 下一轮的准备页或已经开打(连续战斗可能跳过准备页直接开打)
            if self.is_in_prepare(False) or self.is_in_real_battle(False):
                return True
            # 过渡/结算残留画面: 与通用结算一致盲点底部推进, 同时刷新卡死计时
            self.click(self.C_WIN_4, interval=2)
            if timer.reached():
                logger.warning('Next demon retreat round not detected, give up waiting')
                return False




    def run_demon_battle(self, config: GeneralBattleConfig = None) -> bool:
        """
        重写通用战斗
        三轮战斗 战斗过程中检测挑战
        """
        # TODO 战斗过程中切换预设
        logger.hr("General battle start", 2)
        self.current_count += 1
        logger.info(f"Current count: {self.current_count}")
        if config is None:
            config = GeneralBattleConfig()

        # 如果没有锁定队伍。那么可以根据配置设定队伍
        if not config.lock_team_enable:
            logger.info("Lock team is not enable")
            # 如果更换队伍
            if self.current_count == 1:
                self.switch_preset_team(config.preset_enable, config.preset_group, config.preset_team)

            # 点击准备按钮
            # 连续战斗的后续轮次可能跳过准备页直接开打: 已开打则跳过准备,
            # 否则无限等准备按钮会在60秒无操作后被误判卡死(GameStuckError)
            if self.is_in_real_battle(False):
                logger.info("Battle already running, skip prepare stage")
            else:
                self.wait_until_appear(self.I_PREPARE_HIGHLIGHT, wait_time=20)
                self.wait_until_appear(self.I_BUFF, wait_time=10)
                while 1:
                    self.screenshot()
                    if not self.appear(self.I_BUFF):
                        break
                    if self.appear_then_click(self.I_PREPARE_HIGHLIGHT, interval=1.5):
                        continue

                logger.info("Click prepare ensure button")

                # 照顾一下某些模拟器慢的
                sleep(0.1)

        # 绿标
        self.wait_until_disappear(self.I_BUFF)
        if self.is_in_battle(False):
            self.green_mark(config.green_enable, config.green_mark)

        # 新战斗框架: 由 GeneralBattleConfig 生成 options 后交给事件驱动钩子
        strategies, options = self.loadout_from_config(config)
        with battle_wait_options(**options):
            win = self.battle_wait()
        if win:
            return True
        else:
            return False




    def goto_main(self):
        ''' 保持好习惯，一个任务结束了就返回庭院，方便下一任务的开始或者是出错重启
        '''
        logger.info("Exiting DemonRetreat")
        self.goto_page(page_main)






if __name__ == '__main__':
    from module.config.config import Config
    from module.device.device import Device
    c = Config('日常1')
    d = Device(c)
    t = ScriptTask(c, d)
    t.screenshot()

    t.run()

